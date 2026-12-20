#include "FPSPotionUseComponent.h"
#include "../Weapons/Throwables/FPSThrowableComponent.h"
#include "../Weapons/WoodenTorchComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "CampfireFoodCatalog.h"
#include "../Skills/LightningHasteSpeed.h"
#include "PotionVisuals.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../FPSGAMEPlayerController.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelHUDWidget.h"
#include "../Skills/FPSCastingMeshComponent.h"
#include "../Movement/FPSTraversalRules.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "../Weapons/Bow/BowArmsMeshComponent.h"
#include "../Weapons/Kukri/OffhandKukriComponent.h"
#include "../Weapons/Staff/StaffOffhandMeleeComponent.h"
#include "../Weapons/Kukri/KukriWeaponComponent.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Fishing/FishingComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SceneComponent.h"
#include "Sound/SoundBase.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "EngineGlobals.h"

UFPSPotionUseComponent::UFPSPotionUseComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}
bool UFPSPotionUseComponent::IsPotion(const FString& Definition)
{
    return Definition==TEXT("hp_potion")||Definition.StartsWith(TEXT("hp_potion_"))||
        Definition==TEXT("mp_potion")||Definition.StartsWith(TEXT("mp_potion_"));
}
bool UFPSPotionUseComponent::IsDrink(const FString& Definition)
{
    return IsPotion(Definition)||Definition==TEXT("mineral_water")||Definition==TEXT("soda_can");
}
bool UFPSPotionUseComponent::IsBowlDish(const FString& Definition)
{
    return Definition==TEXT("dish_vegetable_meat_soup")||Definition==TEXT("dish_tomato_stir_fry_pork")||
        Definition==TEXT("dish_tomato_scrambled_eggs")||Definition==TEXT("dish_hunter_pot_stew")||
        Definition.StartsWith(TEXT("dish_"));
}
bool UFPSPotionUseComponent::IsShallowPlateDish(const FString& Definition)
{
    return Definition==TEXT("dish_tomato_scrambled_eggs")||Definition==TEXT("dish_tomato_stir_fry_pork")||Definition==TEXT("dish_crystal_dumplings");
}
FString UFPSPotionUseComponent::BowlDishMeshPath(const FString& Definition)
{
    if(Definition==TEXT("dish_tomato_scrambled_eggs"))
        return TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_Dish_TomatoScrambledEggs.SM_Dish_TomatoScrambledEggs");
    if(Definition==TEXT("dish_tomato_stir_fry_pork"))
        return TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_Dish_TomatoStirFryPork.SM_Dish_TomatoStirFryPork");
    if(Definition==TEXT("dish_crystal_dumplings"))
        return TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_Dish_CrystalDumplings.SM_Dish_CrystalDumplings");
    return TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_Dish_VegetableMeatSoup.SM_Dish_VegetableMeatSoup");
}
const TCHAR* UFPSPotionUseComponent::EatingSpoonMeshPath()
{
    return TEXT("/Game/Building/CookingWorkbench20261207/Props/SM_EatingSpoon.SM_EatingSpoon");
}
bool UFPSPotionUseComponent::IsFood(const FString& Definition)
{
    return Definition==TEXT("baguette_bread")||Definition==TEXT("bread")||CampfireFood::Cooked(Definition)!=nullptr||IsBowlDish(Definition);
}
bool UFPSPotionUseComponent::IsAnimatedConsumable(const FString& Definition)
{
    return IsDrink(Definition)||IsFood(Definition);
}
void UFPSPotionUseComponent::BeginPlay()
{
    Super::BeginPlay();AddTickPrerequisiteActor(GetOwner());
    if(auto* Bow=GetOwner()->FindComponentByClass<UBowWeaponComponent>())AddTickPrerequisiteComponent(Bow);
    if(auto* Tool=GetOwner()->FindComponentByClass<UProductionToolComponent>())AddTickPrerequisiteComponent(Tool);
    if(auto* Fish=GetOwner()->FindComponentByClass<UFishingComponent>())AddTickPrerequisiteComponent(Fish);
    HealthMotion.Load(false);ManaMotion.Load(true);WaterMotion.Load(false,TEXT("mineral_water"));
    FoodMotion.Load(false,TEXT("baguette_bread"));
    BreadMotion.Load(false,TEXT("bread"));
    SodaMotion.Load(false,TEXT("soda_can"));
    BowlSpoonMotion.Load(false,TEXT("bowl_spoon_meal"));
    PlateSpoonMotion.Load(false,TEXT("plate_spoon_meal"));
    for(const auto& Food:CampfireFood::Catalog())CookedFoodMotions.FindOrAdd(Food.Cooked).Load(false,*Food.MotionProfile);
    // Retain named handles for existing authoring tools; runtime selection uses the catalog.
    ChickenMotion=CookedFoodMotions.FindRef(TEXT("roasted_chicken_leg"));
    LambRibsMotion=CookedFoodMotions.FindRef(TEXT("roasted_lamb_ribs"));
    SausageMotion=CookedFoodMotions.FindRef(TEXT("roasted_sausage"));
    LargeLambMotion=CookedFoodMotions.FindRef(TEXT("roasted_large_lamb"));
    // Dedicated server only needs motion contact timing above; skip visual meshes, audio, and 1P arm components.
    if(GetNetMode()==NM_DedicatedServer)return;
    TArray<FSoftObjectPath> Paths;
    for(const auto& Tier:PotionVisuals::Tiers())
    {
        Paths.Add(FSoftObjectPath(Tier.Shell));Paths.Add(FSoftObjectPath(Tier.Liquid));Paths.Add(FSoftObjectPath(Tier.Stopper));
    }
    const int32 MeshCount=Paths.Num();
    Paths.Add(FSoftObjectPath(PotionVisuals::LiquidMaterial(false)));
    Paths.Add(FSoftObjectPath(PotionVisuals::LiquidMaterial(true)));
    for(const auto& Tier:PotionVisuals::Tiers())
        Paths.Add(FSoftObjectPath(Tier.LiquidMaterial.IsEmpty()?PotionVisuals::LiquidMaterial(false):Tier.LiquidMaterial));
    const int32 FoodIndex=Paths.Num();
    Paths.Add(FSoftObjectPath(TEXT("/Game/Items/Consumables/Baguette20261003/SM_Baguette.SM_Baguette")));
    Paths.Add(FSoftObjectPath(TEXT("/Game/Items/Consumables/Bread20261003/SM_Bread.SM_Bread")));
    Paths.Add(FSoftObjectPath(TEXT("/Game/Items/Consumables/SodaCan20261003/SM_SodaCan.SM_SodaCan")));
    const int32 AudioIndex=Paths.Num();
    Paths.Add(FSoftObjectPath(TEXT("/Game/Audio/Consumables20261003/S_WaterSwallow_01.S_WaterSwallow_01")));
    Paths.Add(FSoftObjectPath(TEXT("/Game/Audio/Consumables20261003/S_WaterSwallow_02.S_WaterSwallow_02")));
    Paths.Add(FSoftObjectPath(TEXT("/Game/Audio/Consumables20261003/S_WaterSwallow_03.S_WaterSwallow_03")));
    Paths.Add(FSoftObjectPath(TEXT("/Game/Audio/Consumables20261003/S_FoodSwallow.S_FoodSwallow")));
    const int32 CatalogIndex=Paths.Num();
    for(const auto& Food:CampfireFood::Catalog())Paths.Add(FSoftObjectPath(Food.CookedMesh));
    const int32 BowlDishIndex=Paths.Num();
    Paths.Add(FSoftObjectPath(EatingSpoonMeshPath()));
    Paths.Add(FSoftObjectPath(BowlDishMeshPath(TEXT("dish_vegetable_meat_soup"))));
    Paths.Add(FSoftObjectPath(BowlDishMeshPath(TEXT("dish_tomato_stir_fry_pork"))));
    Paths.Add(FSoftObjectPath(BowlDishMeshPath(TEXT("dish_tomato_scrambled_eggs"))));
    Paths.Add(FSoftObjectPath(BowlDishMeshPath(TEXT("dish_crystal_dumplings"))));
    LoadHandle=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate::CreateWeakLambda(this,[this,Paths,MeshCount,FoodIndex,AudioIndex,CatalogIndex,BowlDishIndex]()
    {
        Assets.Reset();LiquidMaterials.Reset();
        for(int32 I=0;I<MeshCount;++I)Assets.Add(Cast<UStaticMesh>(Paths[I].ResolveObject()));
        for(int32 I=MeshCount;I<FoodIndex;++I)LiquidMaterials.Add(Cast<UMaterialInterface>(Paths[I].ResolveObject()));
        FoodMesh=Cast<UStaticMesh>(Paths[FoodIndex].ResolveObject());
        BreadMesh=Cast<UStaticMesh>(Paths[FoodIndex+1].ResolveObject());
        SodaMesh=Cast<UStaticMesh>(Paths[FoodIndex+2].ResolveObject());
        WaterSwallowSounds.Reset();
        for(int32 I=AudioIndex;I<AudioIndex+3;++I)
            if(auto* Sound=Cast<USoundBase>(Paths[I].ResolveObject()))WaterSwallowSounds.Add(Sound);
        FoodSwallowSound=Cast<USoundBase>(Paths[AudioIndex+3].ResolveObject());
        const auto& Catalog=CampfireFood::Catalog();
        for(int32 I=0;I<Catalog.Num();++I)CookedFoodMeshes.Add(Catalog[I].Cooked,Cast<UStaticMesh>(Paths[CatalogIndex+I].ResolveObject()));
        ChickenMesh=CookedFoodMeshes.FindRef(TEXT("roasted_chicken_leg"));LambRibsMesh=CookedFoodMeshes.FindRef(TEXT("roasted_lamb_ribs"));
        SausageMesh=CookedFoodMeshes.FindRef(TEXT("roasted_sausage"));LargeLambMesh=CookedFoodMeshes.FindRef(TEXT("roasted_large_lamb"));
        SpoonMesh=Cast<UStaticMesh>(Paths[BowlDishIndex].ResolveObject());
        if(auto* SoupMesh=Cast<UStaticMesh>(Paths[BowlDishIndex+1].ResolveObject()))
        {DishMeshes.Add(TEXT("dish_vegetable_meat_soup"),SoupMesh);DishMeshes.Add(TEXT("dish_hunter_pot_stew"),SoupMesh);}
        if(auto* PorkMesh=Cast<UStaticMesh>(Paths[BowlDishIndex+2].ResolveObject()))DishMeshes.Add(TEXT("dish_tomato_stir_fry_pork"),PorkMesh);
        if(auto* EggMesh=Cast<UStaticMesh>(Paths[BowlDishIndex+3].ResolveObject()))DishMeshes.Add(TEXT("dish_tomato_scrambled_eggs"),EggMesh);
        if(auto* DumpMesh=Cast<UStaticMesh>(Paths[BowlDishIndex+4].ResolveObject()))DishMeshes.Add(TEXT("dish_crystal_dumplings"),DumpMesh);
    }));
    auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();if(!Camera)return;
    SwallowAudio=NewObject<UAudioComponent>(GetOwner(),TEXT("ConsumableSwallowAudio"));
    GetOwner()->AddInstanceComponent(SwallowAudio);SwallowAudio->SetupAttachment(Camera);
    SwallowAudio->SetAutoActivate(false);SwallowAudio->bAutoDestroy=false;
    SwallowAudio->bAllowSpatialization=false;SwallowAudio->bIsUISound=false;
    SwallowAudio->bStopWhenOwnerDestroyed=true;SwallowAudio->RegisterComponent();
    const auto MakePart=[&](const TCHAR* Name)
    {
        auto* Part=NewObject<UStaticMeshComponent>(GetOwner(),Name);GetOwner()->AddInstanceComponent(Part);
        Part->SetupAttachment(Camera);Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetCanEverAffectNavigation(false);Part->SetCastShadow(false);Part->SetOnlyOwnerSee(true);
        Part->SetVisibleInRayTracing(false);Part->bAffectDistanceFieldLighting=false;
        Part->bReceivesDecals=false;Part->SetVisibility(false);Part->RegisterComponent();return Part;
    };
    Bottle=MakePart(TEXT("HeldPotionBottle"));Liquid=MakePart(TEXT("HeldPotionLiquid"));Stopper=MakePart(TEXT("HeldPotionStopper"));Spoon=MakePart(TEXT("HeldEatingSpoon"));
    FallbackHands=NewObject<UFPSCastingMeshComponent>(GetOwner(),TEXT("PotionFallbackLeftArm"));
    GetOwner()->AddInstanceComponent(FallbackHands);FallbackHands->SetupAttachment(Camera);
    FallbackHands->SetRelativeRotation(FRotator(0,90,0));
    FallbackHands->SetSkeletalMesh(GetDefault<UFPSTraversalSettings>()->ArmsMesh.LoadSynchronous());
    FallbackHands->SetCollisionEnabled(ECollisionEnabled::NoCollision);FallbackHands->SetCanEverAffectNavigation(false);
    FallbackHands->SetCastShadow(false);FallbackHands->SetOnlyOwnerSee(true);FallbackHands->SetVisibility(false);
    FallbackHands->RegisterComponent();FallbackHands->SetComponentTickEnabled(false);
    FallbackHands->HideBoneByName(TEXT("clavicle_r"),EPhysBodyOp::PBO_None);
}
bool UFPSPotionUseComponent::BlocksWeaponAttack(const AActor* Pawn)
{
    const auto* Use = Pawn ? Pawn->FindComponentByClass<UFPSPotionUseComponent>() : nullptr;
    return Use && (Use->IsActive() || Use->IsReturningBow());
}

bool UFPSPotionUseComponent::HandlePrimaryPress()
{
    bOwnsPrimaryRelease = bActive || IsReturningBow();
    if (!bOwnsPrimaryRelease) return false;
    if (!bActive || bReturningFromMeal || !(bFood || bWater || bSoda)) return true;
    if (const auto* Torch=GetOwner()->FindComponentByClass<UWoodenTorchComponent>(); Torch && (Torch->HoldsLeft() || Torch->HoldsRight())) return true;

    if (!bStowOffhand || bWaitingForBow)
    {
        Cancel();
        return true;
    }

    // Mirror a partially lowered weapon onto its raise curve so a click during
    // entry or recovery preserves its current height.
    const float T = Age();
    const float RaiseAge = T < 0.f
        ? FMath::Clamp(-T / OffhandLowerSeconds, 0.f, 1.f) * OffhandRaiseSeconds
        : FMath::Max(0.f, T - Motion.Duration);
    CancelUnsubmittedContact();
    bReturningFromMeal = true;
    StartTime = GetWorld()->GetTimeSeconds() - (Motion.Duration + RaiseAge) / UseRate;
    StopSwallowAudio();
    Bottle->SetVisibility(false);
    ReleaseFoodGrip();
    Liquid->SetVisibility(false);
    Stopper->SetVisibility(false);
    if (Spoon) Spoon->SetVisibility(false);
    if (ActiveHands == FallbackHands && FallbackHands) FallbackHands->SetVisibility(false);
    return true;
}

bool UFPSPotionUseComponent::HandlePrimaryRelease()
{
    const bool WasConsumed = bOwnsPrimaryRelease;
    bOwnsPrimaryRelease = false;
    return WasConsumed;
}

bool UFPSPotionUseComponent::EquippedHandsChanged(const UColdSteelStatusModel& Model,int32 ActiveSlot) const
{
    if(!bActive || UseWeaponSlot==INDEX_NONE)return false;
    const auto* Main=Model.Equipped(ActiveSlot);
    const auto* Off=Model.Equipped(ActiveSlot==6?8:11);
    return ActiveSlot!=UseWeaponSlot ||
        (Main ? UseMainItem!=Main->InstanceId : !UseMainItem.IsEmpty()) ||
        (Off ? UseOffhandItem!=Off->InstanceId : !UseOffhandItem.IsEmpty());
}

const FPotionUseMotion& UFPSPotionUseComponent::MotionFor(const FString& Definition) const
{
    if(const auto* Cooked=CookedFoodMotions.Find(Definition))return *Cooked;
    if(Definition==TEXT("bread"))return BreadMotion;
    if(IsShallowPlateDish(Definition))return PlateSpoonMotion;
    if(IsBowlDish(Definition))return BowlSpoonMotion;
    if(IsFood(Definition))return FoodMotion;
    if(Definition==TEXT("soda_can"))return SodaMotion;
    if(Definition==TEXT("mineral_water"))return WaterMotion;
    return HealthMotion;
}

float UFPSPotionUseComponent::MinimumContactDelay(const FString& Definition) const
{
    const auto& Use=MotionFor(Definition);
    // Remote pawns do not instantiate the owner's first-person offhand rigs.
    // Read that pawn's authoritative equipment, never the host's inventory.
    const auto* Model=ColdSteelAuthority::ForPawn(Cast<APawn>(GetOwner()));
    const bool Stow=Use.bTwoHanded||(Model&&Model->Equipped(Model->Snapshot().ActiveWeaponSlot==6?8:11));
    return (Use.Contact+(Stow?OffhandLowerSeconds:0.f))/LightningHaste::ActionSpeed(GetOwner());
}

void UFPSPotionUseComponent::CancelUnsubmittedContact()
{
    if(!NetworkUseId.IsValid() || bContactSubmitted || bCommitted)return;
    if(const auto* Pawn=Cast<APawn>(GetOwner()))
        if(auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())PS->ServerCancelConsumableUse(NetworkUseId);
    NetworkUseId.Invalidate();
}

void UFPSPotionUseComponent::ReceiveContactResult(FGuid UseId,bool Accepted)
{
    if(!UseId.IsValid() || UseId!=NetworkUseId || !bActive || !bContactSubmitted)return;
    bCommitted=Accepted;
    if(!Accepted)Cancel();
}

bool UFPSPotionUseComponent::TryBegin(const FString& ItemId,const FString& Definition)
{
    auto* Player=Cast<AFPSGAMECharacter>(GetOwner());
    auto* Model=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Player||!Player->IsLocallyControlled()||!Model||!Bottle||!IsAnimatedConsumable(Definition))return false; // M2: 联机放开（本地档案→通道上行）
    if(bActive){Model->Message=bFood?TEXT("正在进食"):TEXT("正在饮用");return false;}
    auto* PS=Player->GetPlayerState<AColdSteelPlayerState>();
    if(GetNetMode()==NM_Client && (!PS || PS->InventoryRequestPending() || Model->IsCampfireInventoryPending()))
    {Model->Message=TEXT("库存正在同步，请稍后使用");return false;}
    if(UFPSThrowableComponent::IsBlockingOtherHandActions(Player))
    {Model->Message=TEXT("请等当前投掷结束后再使用");return false;}
    UFPSThrowableComponent::DropHandheldForOtherAction(Player);
    // Held equipment yields through a lower/use/raise presentation. Active
    // attacks, reloads and spells still own the hand until their action ends.
    if(!Player->CanBeginConsumableUse())
    {Model->Message=TEXT("请等当前动作结束后再使用");return false;}
    const bool bMana=Definition.StartsWith(TEXT("mp_"));
    const bool Water=Definition==TEXT("mineral_water");
    const bool Food=IsFood(Definition);
    const bool BowlDish=IsBowlDish(Definition);
    const bool Soda=Definition==TEXT("soda_can");
    const bool Solid=Food||Soda;
    UStaticMesh* SolidVisual=Soda?SodaMesh.Get():Definition==TEXT("bread")?BreadMesh.Get():FoodMesh.Get();
    if(CampfireFood::Cooked(Definition))SolidVisual=CookedFoodMeshes.FindRef(Definition).Get();
    if(BowlDish)
    {
        SolidVisual=DishMeshes.FindRef(Definition).Get();
        if(!SolidVisual)
        {
            SolidVisual=Cast<UStaticMesh>(FSoftObjectPath(BowlDishMeshPath(Definition)).TryLoad());
            if(SolidVisual)DishMeshes.Add(Definition,SolidVisual);
        }
        if(!SpoonMesh)
            SpoonMesh=Cast<UStaticMesh>(FSoftObjectPath(EatingSpoonMeshPath()).TryLoad());
        if(!SpoonMesh){Model->Message=TEXT("餐勺模型正在加载");return false;}
    }
    const int32 TierIndex=Solid?INDEX_NONE:PotionVisuals::FindTier(Definition);
    if(!Solid&&TierIndex==INDEX_NONE){Model->Message=TEXT("饮用瓶型尚未配置");return false;}
    const int32 Base=Solid?0:TierIndex*3;
    FPotionTierVisual Visual;
    if(Solid)
    {
        if(!SolidVisual){Model->Message=Soda?TEXT("汽水模型正在加载"):TEXT("食物模型正在加载");return false;}
        Visual.GripHeightCm=SolidVisual->GetBounds().Origin.Z;
    }
    else Visual=PotionVisuals::Tiers()[TierIndex];
    const int32 MaterialIndex=Visual.LiquidMaterial.IsEmpty()?(bMana?1:0):TierIndex+2;
    if(Water)
    {
        // Resolve this drink's own parts at use time. A failed preload must not
        // leave an imported bottle permanently unavailable in this pawn.
        if(Assets.Num()<Base+3)Assets.SetNum(Base+3);
        Assets[Base]=Cast<UStaticMesh>(FSoftObjectPath(Visual.Shell).TryLoad());
        Assets[Base+1]=Cast<UStaticMesh>(FSoftObjectPath(Visual.Liquid).TryLoad());
        Assets[Base+2]=Cast<UStaticMesh>(FSoftObjectPath(Visual.Stopper).TryLoad());
        if(LiquidMaterials.Num()<=MaterialIndex)LiquidMaterials.SetNum(MaterialIndex+1);
        LiquidMaterials[MaterialIndex]=Cast<UMaterialInterface>(FSoftObjectPath(Visual.LiquidMaterial).TryLoad());
    }
    if(!Solid&&(!Assets.IsValidIndex(Base+2)||!Assets[Base]||!Assets[Base+1]||!Assets[Base+2]||
        !LiquidMaterials.IsValidIndex(MaterialIndex)||!LiquidMaterials[MaterialIndex]))
    {
        Model->Message=Water?TEXT("矿泉水模型加载失败"):TEXT("饮用动作资源正在加载");
        if(Water)UE_LOG(LogTemp,Warning,TEXT("MineralWater visual load failed: shell=%s liquid=%s cap=%s material=%s"),
            *Visual.Shell,*Visual.Liquid,*Visual.Stopper,*Visual.LiquidMaterial);
        return false;
    }
    // Bottle geometry is shared by HP/MP. Keep a common grasp and the existing
    // mouth-to-hand distance; height differences move only the bottle's bottom.
    Motion=MotionFor(Definition);
    if(!BowlDish)Motion.GripHeight=Visual.GripHeightCm;
    if(Motion.Keys.IsEmpty()){Model->Message=TEXT("消耗品动作尚未加载");return false;}
    if(Food&&!BowlDish)
    {
        const auto& Bounds=SolidVisual->GetBounds();
        Motion.PrepareFirstPersonFood(Bounds.Origin+FVector(0,0,Bounds.BoxExtent.Z));
    }
    // Resolve ownership, not visibility: the inventory temporarily hides native
    // sword/tool/staff arms, which return as soon as the menu closes.
    auto* NativeHands=Player->ConsumableHands();
    auto* UseHands=Motion.bTwoHanded?FallbackHands.Get():(NativeHands?Cast<UFPSCastingMeshComponent>(NativeHands):FallbackHands.Get());
    if(!UseHands || !UseHands->GetSkeletalMeshAsset() || !UseHands->bApplyLeftHandCast || UseHands->GetBoneIndex(TEXT("hand_l"))<0)
    {Model->Message=TEXT("消耗品手部动作资源正在加载");return false;}
    // Closing the inventory clears its Selected string, which may be ItemId's
    // caller-owned storage. Keep the instance identity through contact settlement.
    const FString PendingItemId=ItemId;
    auto* PC=Cast<AFPSGAMEPlayerController>(Player->GetController());
    if(PC&&PC->GetColdSteelHUD()&&PC->GetColdSteelHUD()->IsInventoryOpen())PC->GetColdSteelHUD()->ToggleInventory();
    // The HUD is FPS-specific; the input gate accepts any actual controller.
    // Do not turn a valid controller without that HUD into a null/blocking one.
    if(AFPSGAMEPlayerController::BlocksOngoingActions(Cast<APlayerController>(Player->GetController())))return false;
    Player->PrepareForConsumableUse();
    Bottle->SetStaticMesh(Solid?SolidVisual:Assets[Base].Get());
    Bottle->SetRelativeScale3D(FVector(Motion.LeftObjectScale));
    if(Spoon){Spoon->SetStaticMesh(BowlDish?SpoonMesh.Get():nullptr);Spoon->SetRelativeScale3D(FVector(Motion.RightObjectScale));Spoon->SetVisibility(false);}
    if(!Solid)
    {
        Liquid->SetStaticMesh(Assets[Base+1]);Stopper->SetStaticMesh(Assets[Base+2]);
        Liquid->SetMaterial(0,LiquidMaterials[MaterialIndex]);
    }
    bFood=Food;bBowlSpoon=BowlDish;bSecondSwallowPlayed=false;bBowlDrinkPlayed=false;bWater=Water;bSoda=Soda;LastWaterLevel=-1.f;WaterMaterial=nullptr;
    if(bWater)
    {
        const auto* Item=Model->FindItem(PendingItemId);if(!Item)return false;
        const int32 Uses=FMath::Clamp(int32(ColdSteelInventory::Number(*Item,TEXT("remainingUses"),2)),1,2);
        WaterStartFill=Uses*.5f;WaterEndFill=(Uses-1)*.5f;
        WaterBottomCm=Visual.LiquidBottomCm;WaterFullCm=Visual.LiquidFullCm;
        WaterMaterial=UMaterialInstanceDynamic::Create(LiquidMaterials[MaterialIndex],this);
        Liquid->SetMaterial(0,WaterMaterial);
    }
    StopSwallowAudio();bSwallowStarted=false;
    UsingItem=PendingItemId;PresentationDefinition=*Definition;++PresentationSerial;
    const auto* Bow=Player->FindComponentByClass<UBowWeaponComponent>();
    bBowSupport=!Motion.bTwoHanded&&Bow&&Bow->IsEquipped()&&UseHands==Bow->ArmsMesh();
    bWaitingForBow=bBowSupport&&!Bow->IsCastHandoffReady();
    bStowOffhand=Motion.bTwoHanded||Model->Equipped(Model->Snapshot().ActiveWeaponSlot==6?8:11);
    bCommitted=bUncapped=bDiscarded=false;
    // Keep every authored contact/audio/release time relative to actual use;
    // the leading equipment transition must never consume the item early.
    UseRate=LightningHaste::ActionSpeed(GetOwner());
    StartTime=GetWorld()->GetTimeSeconds()+(bStowOffhand?OffhandLowerSeconds/UseRate:0.f);
    ArmPose.Reset();RightArmPose.Reset();ActiveHands=UseHands;LastHandPoseFrame=MAX_uint64;
    if(Motion.bTwoHanded)
    {
        FallbackHands->UnHideBoneByName(TEXT("clavicle_r"));BeginEquipmentStow();
    }
    if(ActiveHands.IsValid())AddTickPrerequisiteComponent(ActiveHands.Get());
    UseWeaponSlot=Model->Snapshot().ActiveWeaponSlot;
    const auto* Main=Model->Equipped(UseWeaponSlot);
    const auto* Off=Model->Equipped(UseWeaponSlot==6?8:11);
    UseMainItem=Main?Main->InstanceId:FString();
    UseOffhandItem=Off?Off->InstanceId:FString();
    bActive=true;SetComponentTickEnabled(true);
    bContactSubmitted=false;
    if(GetNetMode()==NM_Client)
    {
        NetworkUseId=FGuid::NewGuid();
        PS->ServerBeginConsumableUse(Player,NetworkUseId,UsingItem,PresentationDefinition);
    }
    Model->Message=(bFood?TEXT("食用"):TEXT("饮用"))+ColdSteelInventory::Text(Model->CreateItem(Definition),TEXT("name"));return true;
}
float UFPSPotionUseComponent::Age() const
{return !bActive?0.f:bWaitingForBow?-FBowCastHandPose::Seconds:float(GetWorld()->GetTimeSeconds()-StartTime)*UseRate;}
float UFPSPotionUseComponent::OffhandLowerWeight() const
{
    if(IsReturningBow())return BowReturnWeight*(1.f-FPotionUseMotion::Ease(
        (float(GetWorld()->GetTimeSeconds()-BowReturnStartedAt)*UseRate-BowReturnHoldSeconds)/OffhandRaiseSeconds));
    if(!IsStowingOffhand())return 0.f;
    const float T=Age();
    return PotionEquipmentHandoff::Weight(T,Motion.Duration);
}
bool UFPSPotionUseComponent::IsOffhandWeaponHidden() const
{
    if(!IsStowingOffhand())return false;
    const float T=Age();
    return T>=0.f&&T<Motion.Duration;
}
void UFPSPotionUseComponent::ApplyHandPose(UFPSCastingMeshComponent& Mesh)
{
    if(!bActive||ActiveHands.Get()!=&Mesh)return;
    if(bWaitingForBow)return;
    const float T=Age();
    // Keep the original equipped grasp while lowering/raising the entire rig.
    // Only the use phase takes over the native arm and fingers.
    if(T<0.f||T>=Motion.Duration){LastHandPoseFrame=GFrameCounter;return;}
    FTransform PalmWorld,WristWorld;
    if(ArmPose.Apply(Mesh,Motion,T,PalmWorld,false,nullptr,Motion.bTwoHanded,&WristWorld))
    {
        LastHandPoseFrame=GFrameCounter;
        const FTransform ObjectWorld=Motion.ObjectFromPalm(PalmWorld);
        if(bFood&&T>=Motion.Grab&&T<Motion.Release&&Bottle->GetAttachParent()!=&Mesh)
        {
            // Weapon rigs can move after bone evaluation (sway, bow recoil,
            // offhand stow). Attach once in the binding's actual wrist scale
            // so those final transforms carry both the fingers and the food.
            Bottle->AttachToComponent(&Mesh,FAttachmentTransformRules::KeepRelativeTransform,TEXT("hand_l"));
            Bottle->SetRelativeTransform(ObjectWorld.GetRelativeTransform(WristWorld));
        }
        UpdateBottle(ObjectWorld);
        if(Motion.bTwoHanded)
        {
            if(bBowlSpoon&&Motion.bIndependentRightHand)
            {
                // Independent right-hand spoon scoop trajectory: right hand drives
                // SM_EatingSpoon attached to hand_r while left hand holds the bowl.
                const FTransform RightTarget=Motion.RightPalmAt(T);
                FTransform RightPalmWorld,RightWristWorld;
                if(RightArmPose.Apply(Mesh,Motion,T,RightPalmWorld,true,&RightTarget,true,&RightWristWorld)&&Spoon)
                {
                    const FTransform SpoonWorld=Motion.RightObjectFromPalm(RightPalmWorld);
                    const bool ShowSpoon=T>=Motion.Grab&&T<Motion.Release&&!bDiscarded;
                    if(ShowSpoon&&Spoon->GetAttachParent()!=&Mesh)
                    {
                        Spoon->AttachToComponent(&Mesh,FAttachmentTransformRules::KeepRelativeTransform,TEXT("hand_r"));
                        Spoon->SetRelativeTransform(SpoonWorld.GetRelativeTransform(RightWristWorld));
                    }
                    Spoon->SetVisibility(ShowSpoon);
                }
            }
            else if(const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();Camera&&Bottle)
            {
                // Solve the support hand from the achieved food transform, so
                // it cannot drift when the primary arm adjusts its reach.
                const FTransform Object=ObjectWorld.GetRelativeTransform(Camera->GetComponentTransform());
                const FQuat RightPalm=Object.GetRotation()*Motion.ObjectRotation.Inverse()*
                    Motion.PalmBasis(true);
                const FTransform Target(RightPalm,Object.TransformPosition(Motion.RightObjectGrip)-RightPalm.RotateVector(Motion.RightGripInPalm));
                FTransform Result;RightArmPose.Apply(Mesh,Motion,T,Result,true,&Target,true);
            }
        }
    }
}
void UFPSPotionUseComponent::ReleaseFoodGrip()
{
    auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();
    if(bFood&&Bottle&&ActiveHands.IsValid()&&Bottle->GetAttachParent()==ActiveHands.Get()&&Camera)
        Bottle->AttachToComponent(Camera,FAttachmentTransformRules::SnapToTargetIncludingScale);
    if(Spoon&&ActiveHands.IsValid()&&Spoon->GetAttachParent()==ActiveHands.Get()&&Camera)
        Spoon->AttachToComponent(Camera,FAttachmentTransformRules::SnapToTargetIncludingScale);
}
void UFPSPotionUseComponent::UpdateBottle(const FTransform& World)
{
    const float T=Age();
    const bool Show=T>=Motion.Grab&&T<Motion.Release&&!bDiscarded;
    if(!bFood)Bottle->SetWorldTransform(World);
    Bottle->SetVisibility(Show);
    if(bFood||bSoda)
    {
        Liquid->SetVisibility(false);Stopper->SetVisibility(false);
        return;
    }
    if(bWater)
    {
        const FQuat Rotation=World.GetRotation();
        // The same solved palm carries the bottle, cap and liquid. Collapse the
        // cavity's upper rings onto the fill plane, without narrowing the water.
        const float Progress=bCommitted?1.f:FPotionUseMotion::Ease((T-Motion.DrinkStart)/(Motion.Contact-Motion.DrinkStart));
        const float Fill=FMath::Lerp(WaterStartFill,WaterEndFill,Progress);
        const float Level=FMath::Lerp(WaterBottomCm,WaterFullCm,Fill);
        if(WaterMaterial&&!FMath::IsNearlyEqual(Level,LastWaterLevel,.001f))
        {WaterMaterial->SetScalarParameterValue(TEXT("FillHeightCm"),Level);LastWaterLevel=Level;}
        Liquid->SetWorldTransform(World);Liquid->SetVisibility(Show&&Fill>.001f);
        const float Open=FPotionUseMotion::Ease((T-.47f)/.17f);
        // Recap while lowering the bottle, without a separate closing pause.
        // The drink endpoint also keeps the cap off for the full sip duration.
        const float CloseStart=Motion.DrinkEnd;
        const float Close=FPotionUseMotion::Ease((T-CloseStart)/.30f);
        const float Lift=Open*(1.f-Close);
        FTransform Cap=World;
        Cap.SetRotation(Rotation*FQuat(FVector::UpVector,FMath::DegreesToRadians(240.f*Lift)));
        Cap.AddToTranslation(Rotation.RotateVector(FVector(0,0,1.4f*Lift)));
        Stopper->SetWorldTransform(Cap);
        Stopper->SetVisibility(Show&&(T<Motion.Uncap||T>=CloseStart));
        return;
    }
    Stopper->SetWorldTransform(World);Stopper->SetVisibility(Show&&T<Motion.Uncap&&!bUncapped);
    const float Fill=1.f-FPotionUseMotion::Ease((T-Motion.DrinkStart)/(Motion.DrinkEnd-Motion.DrinkStart));
    FTransform Fluid=World;Fluid.SetScale3D(FVector(1,1,FMath::Max(.015f,Fill)));
    Fluid.AddToTranslation(World.GetRotation().RotateVector(FVector(0,0,.62f*(1.f-Fill))));
    Liquid->SetWorldTransform(Fluid);Liquid->SetVisibility(Show&&!bCommitted&&Fill>.015f);
}
void UFPSPotionUseComponent::Discard(UStaticMeshComponent* Visual,const FVector& Velocity,float Lifetime)
{
    if(!Visual||!Visual->GetStaticMesh())return;
    if(auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>();Body&&Body->PresentConsumableDiscard(Visual,Velocity,Lifetime))return;
    const auto* Camera=GetOwner()->FindComponentByClass<UCameraComponent>();if(!Camera)return;
    FActorSpawnParameters Params;Params.Owner=GetOwner();Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Prop=GetWorld()->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(),Visual->GetComponentTransform(),Params);
    if(!Prop)return;
    auto* Mesh=Prop->GetStaticMeshComponent();Mesh->SetMobility(EComponentMobility::Movable);Mesh->SetStaticMesh(Visual->GetStaticMesh());
    Mesh->SetCanEverAffectNavigation(false);Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Mesh->SetCollisionObjectType(ECC_PhysicsBody);Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    Mesh->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);Mesh->SetCollisionResponseToChannel(ECC_WorldDynamic,ECR_Block);
    Mesh->SetSimulatePhysics(true);Mesh->SetMassOverrideInKg(NAME_None,.12f,true);Mesh->SetUseCCD(true);
    Mesh->SetPhysicsLinearVelocity(GetOwner()->GetVelocity()+Camera->GetComponentTransform().TransformVectorNoScale(Velocity));
    Mesh->SetPhysicsAngularVelocityInDegrees(Camera->GetComponentTransform().TransformVectorNoScale(FVector(-210,360,180)));
    Prop->SetLifeSpan(Lifetime);
}
void UFPSPotionUseComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(IsReturningBow())
    {
        const auto* ReturningPlayer=Cast<AFPSGAMECharacter>(GetOwner());
        const auto* ReturningHealth=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
        const auto* ReturningBow=GetOwner()->FindComponentByClass<UBowWeaponComponent>();
        if(!ReturningPlayer||ReturningPlayer->IsTraversing()||!ReturningBow||!ReturningBow->IsEquipped()
            ||(ReturningHealth&&ReturningHealth->IsDead())){Finish();return;}
        const float Weight=OffhandLowerWeight();
        if(Weight<=UE_SMALL_NUMBER){Finish();return;}
        if(EquipmentPivot)
        {
            EquipmentPivot->SetRelativeLocation(FVector(-18,0,-140)*Weight);
            EquipmentPivot->SetRelativeScale3D(FVector(Weight>=1.f-UE_KINDA_SMALL_NUMBER?.0001f:1.f));
        }
        return;
    }
    if(!bActive)return;
    const auto* Player=Cast<AFPSGAMECharacter>(GetOwner());
    const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!Player||!Health||Health->IsDead()||Player->IsTraversing()||Player->IsDodging()||Player->IsSliding()||
        AFPSGAMEPlayerController::BlocksActionContinuation(Cast<APlayerController>(Player->GetController())))
    {Cancel();return;}
    if(bWaitingForBow)
    {
        const auto* Bow=Player->FindComponentByClass<UBowWeaponComponent>();
        if(!Bow||!Bow->IsEquipped()||ActiveHands.Get()!=Bow->ArmsMesh()){Cancel();return;}
        if(!Bow->IsCastHandoffReady())return;
        // The existing grab/sip/contact/discard clock starts only after the
        // right hand has taken the bow. Do not settle inventory in the lead-in.
        bWaitingForBow=false;StartTime=GetWorld()->GetTimeSeconds();
    }
    if(ActiveHands==FallbackHands && FallbackHands)FallbackHands->SetVisibility(!bReturningFromMeal&&(!Motion.bTwoHanded||(Age()>=0.f&&Age()<Motion.Duration)));
    // Some weapon arms are sampled manually and have their component tick
    // disabled. Keep the drink pose and its held model updating in that case,
    // without evaluating a normally sampled arm twice in the same frame.
    if(ActiveHands.IsValid()&&LastHandPoseFrame!=GFrameCounter)
    {
        ActiveHands->TickAnimation(0.f,false);ActiveHands->RefreshBoneTransforms();
    }
    const float T=Age();
    if(Motion.bTwoHanded&&EquipmentPivot)
    {
        const float Weight=OffhandLowerWeight();
        EquipmentPivot->SetRelativeLocation(FVector(-18,0,-140)*Weight);
        // Collapse only the presentation parent after it has left the frame.
        // Native visibility/equipment state is never overwritten.
        EquipmentPivot->SetRelativeScale3D(FVector(IsOffhandWeaponHidden()?.0001f:1.f));
    }
    if(bReturningFromMeal)
    {
        // The skipped part of the timeline must never reach the inventory contact.
        if(T>=Motion.Duration+OffhandRaiseSeconds)Finish();
        return;
    }
    if(!bSwallowStarted&&T>=Motion.DrinkStart&&T<Motion.DrinkEnd)
    {
        bSwallowStarted=true;
        if(bBowlSpoon)PlayHydrationAudio(0.f);
        else if(bFood)PlayFoodSwallow();
        else PlayHydrationAudio(Motion.DrinkEnd-T);
    }
    if(bBowlSpoon&&!bSecondSwallowPlayed&&Motion.SecondSwallowTime>0.f&&T>=Motion.SecondSwallowTime&&T<Motion.DrinkEnd)
    {
        bSecondSwallowPlayed=true;
        PlayHydrationAudio(0.f);
    }
    if(bBowlSpoon&&!bBowlDrinkPlayed&&Motion.BowlDrinkTime>0.f&&T>=Motion.BowlDrinkTime&&T<Motion.DrinkEnd)
    {
        bBowlDrinkPlayed=true;
        PlayHydrationAudio(FMath::Max(.45f,Motion.DrinkEnd-T));
    }
    if(!bFood&&!bSoda&&T>=Motion.Uncap&&!bUncapped){bUncapped=true;if(!bWater)Discard(Stopper,FVector(80,-140,160),2.5f);Stopper->SetVisibility(false);}
    if(T>=Motion.Contact&&!bCommitted&&!bContactSubmitted)
    {
        auto* Model=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        // Publication calls ApplyColdSteelProfile and UI listeners synchronously.
        // Mark contact before that callback so any nested interruption cannot
        // treat an already consumed bottle as an uncommitted action.
        // Local authority commits inline. A guest has only submitted an intent
        // until its PlayerState receives the authority's matching receipt.
        bContactSubmitted=GetNetMode()==NM_Client;
        bCommitted=!bContactSubmitted;
        const bool Applied=Model&&Model->UseConsumableAtContact(UsingItem,true);
        if(!bActive)return;
        if(!Applied){bCommitted=false;bContactSubmitted=false;Cancel();return;}
        if(!bWater)Liquid->SetVisibility(false);
    }
    if(T>=Motion.Release&&!bDiscarded){bDiscarded=true;if(bCommitted&&!bWater&&!bFood&&!bSoda)Discard(Bottle,FVector(540,-360,190),7.f);Bottle->SetVisibility(false);if(Spoon)Spoon->SetVisibility(false);ReleaseFoodGrip();Liquid->SetVisibility(false);Stopper->SetVisibility(false);}
    if(T>=Motion.Duration+(bStowOffhand?OffhandRaiseSeconds:0.f))Finish();
}
void UFPSPotionUseComponent::Cancel()
{
    StopSwallowAudio();
    // A second cancellation is a new priority interruption (switch, death,
    // traversal). It must release the temporary parent before equipment changes.
    if(IsReturningBow()){Finish();return;}
    if(!bActive)return;
    if(bBowSupport&&!bWaitingForBow&&Age()<Motion.Duration)
        if(const auto* Bow=GetOwner()->FindComponentByClass<UBowWeaponComponent>();Bow&&Bow->ArmsMesh())
            Bow->ArmsMesh()->CaptureLeftReturn(.18f);
    // Before contact there is no inventory mutation. After contact the empty
    // bottle can drop, but the successful save/effect must never be refunded.
    if(bCommitted&&!bDiscarded&&!bWater&&!bFood&&!bSoda)Discard(Bottle,FVector(40,-40,-50),5.f);
    const auto* Player=Cast<AFPSGAMECharacter>(GetOwner());
    const auto* Bow=GetOwner()->FindComponentByClass<UBowWeaponComponent>();
    const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
    const float ReturnWeight=Motion.bTwoHanded&&Bow&&Bow->IsEquipped()&&Player
        &&!Player->IsResolvingActionInterrupt()&&!Player->IsTraversing()&&!Player->IsDodging()&&!Player->IsSliding()&&(!Health||!Health->IsDead())?OffhandLowerWeight():0.f;
    if(ReturnWeight>UE_SMALL_NUMBER)
    {
        // Keep the roots under the already lowered parent while Finish hides
        // the food and releases gameplay ownership. Do not snap to identity.
        auto ReturningRoots=MoveTemp(EquipmentRoots);
        Finish();EquipmentRoots=MoveTemp(ReturningRoots);
        BowReturnWeight=ReturnWeight;BowReturnStartedAt=GetWorld()->GetTimeSeconds();
        // BeginEquipmentFrame may already have reset this parent's transform
        // for native IK. A cancellation in the post-update tick must reapply
        // the lower pose now, rather than expose the weapon for one frame.
        if(EquipmentPivot)
        {
            EquipmentPivot->SetRelativeLocation(FVector(-18,0,-140)*ReturnWeight);
            EquipmentPivot->SetRelativeScale3D(FVector(ReturnWeight>=1.f-UE_KINDA_SMALL_NUMBER?.0001f:1.f));
        }
        SetComponentTickEnabled(true);return;
    }
    Finish();
}
void UFPSPotionUseComponent::Finish()
{
    CancelUnsubmittedContact();
    NetworkUseId.Invalidate();bContactSubmitted=false;
    bReturningFromMeal=false;
    BowReturnWeight=0.f;
    if(Bottle){Bottle->SetVisibility(false);Bottle->SetRelativeScale3D(FVector::OneVector);}
    if(Spoon){Spoon->SetVisibility(false);Spoon->SetRelativeScale3D(FVector::OneVector);}
    ReleaseFoodGrip();
    if(ActiveHands.IsValid())RemoveTickPrerequisiteComponent(ActiveHands.Get());
    RestoreEquipment();
    bActive=false;bBowlSpoon=false;bSecondSwallowPlayed=false;bBowlDrinkPlayed=false;bStowOffhand=false;bBowSupport=bWaitingForBow=false;UsingItem.Reset();ActiveHands.Reset();ArmPose.Reset();RightArmPose.Reset();SetComponentTickEnabled(false);
    if(Liquid)Liquid->SetVisibility(false);if(Stopper)Stopper->SetVisibility(false);
    if(FallbackHands){FallbackHands->SetVisibility(false);FallbackHands->HideBoneByName(TEXT("clavicle_r"),EPhysBodyOp::PBO_None);}
}
void UFPSPotionUseComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    StopSwallowAudio();Finish();LoadHandle.Reset();Super::EndPlay(Reason);
}
