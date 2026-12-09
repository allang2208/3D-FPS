#include "FPSPlayerBodyComponent.h"
#include "../Weapons/Kukri/KukriWeaponComponent.h"
#include "../Weapons/Shield/ShieldAudioSubsystem.h"
#include "../Weapons/Shield/ShieldImpactFXSubsystem.h"
#include "Components/DynamicMeshComponent.h"
#include "FPSPlayerBodyAnimInstance.h"
#include "../FPSGAMECharacter.h"
#include "../Items/FPSPotionUseComponent.h"
#include "../Items/CampfireFoodCatalog.h"
#include "../Items/PotionVisuals.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

bool UFPSPlayerBodyComponent::PresentConsumableDiscard(UStaticMeshComponent* Source,const FVector& Velocity,float)
{
    if(FPSPlayerBodyWorldBodySuppressed()||!BodyAnimation)return false;
    auto* Potion=GetOwner()->FindComponentByClass<UFPSPotionUseComponent>();if(!Potion)return false;
    if(LocalConsumableSerial!=Potion->PresentationSerial){LocalConsumableSerial=Potion->PresentationSerial;PendingDiscardFlags=0;bPendingBottleDrop=false;}
    if(Source==Potion->Bottle)bPendingBottleDrop=Velocity.Z<0.f;
    PendingDiscardFlags|=Source==Potion->Stopper?4:1;PendingDiscardUntil=ServerClock()+.3f;
    // Keep the accepted first-person release origin. Remote viewers and F6 use
    // the body's achieved hand; neither path spawns a second local bottle.
    return IsThirdPersonViewEnabled();
}
void UFPSPlayerBodyComponent::CreateConsumable(FName Definition)
{
    ++ConsumableRequest;if(ConsumableLoad){ConsumableLoad->CancelHandle();ConsumableLoad.Reset();}
    for(const auto& Part:ConsumableParts)if(Part)Part->DestroyComponent();ConsumableParts.Reset();ConsumableLiquid=nullptr;
    WorldConsumable=Definition;LastLiquidLevel=-10000.f;
    if(BodyAnimation)
    {
        BodyAnimation->bHasConsumeProp=false;
        BodyAnimation->CookedFoodTrajectory.Reset();
    }
    if(Definition.IsNone()||GetNetMode()==NM_DedicatedServer)return;
    TArray<FSoftObjectPath> Paths;const FString Name=Definition.ToString();
    const bool BowlDish=UFPSPotionUseComponent::IsBowlDish(Name);
    const int32 Tier=PotionVisuals::FindTier(Name);
    if(Tier!=INDEX_NONE)
    {
        const auto& V=PotionVisuals::Tiers()[Tier];
        Paths={FSoftObjectPath(V.Shell),FSoftObjectPath(V.Liquid),FSoftObjectPath(V.Stopper),
            FSoftObjectPath(V.LiquidMaterial.IsEmpty()?PotionVisuals::LiquidMaterial(Name.StartsWith(TEXT("mp_"))):V.LiquidMaterial)};
    }
    else if(BowlDish)
        Paths={FSoftObjectPath(UFPSPotionUseComponent::BowlDishMeshPath(Name)),
            FSoftObjectPath(UFPSPotionUseComponent::EatingSpoonMeshPath())};
    else if(Name==TEXT("bread")||Name==TEXT("baguette_bread"))
        Paths={FSoftObjectPath(Name==TEXT("bread")?TEXT("/Game/Items/Consumables/Bread20261003/SM_Bread.SM_Bread")
            :TEXT("/Game/Items/Consumables/Baguette20261003/SM_Baguette.SM_Baguette"))};
    else if(Name==TEXT("soda_can"))Paths={FSoftObjectPath(TEXT("/Game/Items/Consumables/SodaCan20261003/SM_SodaCan.SM_SodaCan"))};
    else if(const auto* Food=CampfireFood::Cooked(Name))Paths={FSoftObjectPath(Food->CookedMesh)};
    else return;
    const uint32 Request=ConsumableRequest;
    TArray<FSoftObjectPath> Wanted;for(const auto& P:Paths)if(!P.IsNull())Wanted.AddUnique(P);
    ConsumableLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Wanted,FStreamableDelegate::CreateWeakLambda(this,[this,Paths,Request,BowlDish]()
    {
        if(Request!=ConsumableRequest||!GetBodyMesh())return;
        ConsumableParts.SetNum(3);
        for(int32 I=0;I<3&&I<Paths.Num();++I)if(auto* Asset=Cast<UStaticMesh>(Paths[I].ResolveObject()))
        {
            auto* Part=NewObject<UStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);GetOwner()->AddInstanceComponent(Part);
            const FName AttachSocket=(BowlDish&&I==1)?FName(TEXT("hand_r")):FName(TEXT("hand_l"));
            Part->SetStaticMesh(Asset);Part->SetupAttachment(GetBodyMesh(),AttachSocket);
            Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);Part->SetCanEverAffectNavigation(false);
            Part->SetVisibleInRayTracing(false);Part->bAffectDistanceFieldLighting=false;Part->bReceivesDecals=false;
            Part->SetVisibility(false);
            Part->RegisterComponent();ConsumableParts[I]=Part;
            if(BowlDish&&I==1&&BodyAnimation)
            {
                // Front lip contact point of SM_EatingSpoon in spoon-local cm (for subtle 3P lip-sip alignment).
                BodyAnimation->ConsumePropContact=FVector(10.2,0.,0.05);
                BodyAnimation->bHasConsumeProp=true;
            }
            else if(!BowlDish&&I==0&&BodyAnimation)
            {
                const auto Bounds=Asset->GetBounds();
                BodyAnimation->ConsumePropContact=Bounds.Origin+FVector(0,0,Bounds.BoxExtent.Z);
                if(const auto* Use=GetOwner()->FindComponentByClass<UFPSPotionUseComponent>())
                {
                    if(const auto* Food=Use->CookedFoodMotions.Find(WorldConsumable.ToString()))
                    {
                        BodyAnimation->ConsumePropContact=Food->BiteInObject;
                        if(!Food->bTwoHanded&&!Food->Keys.IsEmpty())
                            BodyAnimation->CookedFoodTrajectory=MakeShared<FPotionUseMotion>(*Food);
                    }
                }
                BodyAnimation->bHasConsumeProp=true;
            }
            if(I==1&&Paths.Num()>3)if(auto* Material=Cast<UMaterialInterface>(Paths[3].ResolveObject()))
            {ConsumableLiquid=UMaterialInstanceDynamic::Create(Material,this);Part->SetMaterial(0,ConsumableLiquid);}
        }
        UpdateConsumable(DisplayState.Contacts);
    }));
}
void UFPSPlayerBodyComponent::UpdateConsumable(const FFPSBodyMotionSample& Sample)
{
    if(WorldConsumable!=Sample.Consumable)CreateConsumable(Sample.Consumable);
    if(WorldConsumableSerial!=Sample.ConsumableSerial){WorldConsumableSerial=Sample.ConsumableSerial;WorldDiscardFlags=0;QueuedWorldDiscards=0;}
    const bool OwnerFirst=Character.IsValid()&&Character->IsLocallyControlled()&&!IsThirdPersonViewEnabled();
    for(int32 I=0;I<ConsumableParts.Num();++I)if(auto* Part=ConsumableParts[I].Get())
    {
        Part->SetRelativeTransform(Sample.Props[I]);
        const bool Show=(Sample.PropVisibility&(1<<I))&&!IsWorldBodyPresentationHidden();
        if(Part->IsVisible()!=Show)Part->SetVisibility(Show);
        FPSBodyEquipment::ApplyOwnerVisibilityFlags(Part,false,OwnerFirst);
        FPSBodyEquipment::ApplyShadowFlags(Part,Show&&ShouldWorldBodyCastShadow());
        if((Sample.DiscardFlags&(1<<I))&&!(WorldDiscardFlags&(1<<I)))
        {
            // Delay detachment until the body has published this frame's achieved
            // hand IK. The attached transform then matches the last held frame.
            QueuedWorldDiscards|=1<<I;WorldDiscardFlags|=1<<I;
            if(I==0)bQueuedBottleDrop=Sample.DroppedBottle;
        }
    }
    if(ConsumableLiquid&&LastLiquidLevel!=Sample.LiquidLevel)
    {LastLiquidLevel=Sample.LiquidLevel;ConsumableLiquid->SetScalarParameterValue(TEXT("FillHeightCm"),Sample.LiquidLevel);}
}
void UFPSPlayerBodyComponent::OnBodyPoseFinalized()
{
    UpdateAppearanceFallbackPose();
    UpdateSwordGripMount();
    UpdateKukriPresentation();
    UpdateObserverKukriRifts();
    PresentBeiweiTrail();
    PresentSwordSweepRift();
    PresentRidgeGather();
    PresentOathRune();
    // Remote 3P Shield audio & FX triggers via replicated ShieldPose edge (zero extra RPC/Actor; DS suppressed inside subsystems).
    if(Character.IsValid()&&!Character->IsLocallyControlled())
    {
        UWorld* World=GetWorld();
        auto* ShieldFX=World?World->GetSubsystem<UShieldImpactFXSubsystem>():nullptr;
        auto* ShieldAudio=World?World->GetSubsystem<UShieldAudioSubsystem>():nullptr;
        const uint8 PoseMode=ReplicatedState.ShieldPose;
        const FVector Loc=Character->GetActorLocation();
        // Always release active charge wake & prep latch on any exit from ShieldCharge (including 8 -> 7 Slam combo cancel).
        if(PoseMode!=8)
        {
            if(RemoteShieldChargeWakeSlot!=INDEX_NONE)
            {
                if(ShieldFX) ShieldFX->EndShieldChargeWake(RemoteShieldChargeWakeSlot,true);
                RemoteShieldChargeWakeSlot=INDEX_NONE;
            }
            bRemoteShieldChargePrepSent=false;
        }
        if(PoseMode==7&&ReplicatedState.ShieldPoseProgress>=.11f&&LastRemoteShieldFxMode!=7)
        {
            LastRemoteShieldFxMode=7;
            if(ShieldFX)
            {
                const FVector Fwd=Character->GetActorForwardVector().GetSafeNormal2D(SMALL_NUMBER,FVector::ForwardVector);
                ShieldFX->EmitShieldSlamSweep(Loc+FVector(0.f,0.f,48.f)+Fwd*18.f,
                    Fwd,320.f,60.f,nullptr,false);
            }
            if(ShieldAudio)
                ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::Whoosh,Loc,true,0.92f,0.92f);
        }
        else if(PoseMode==8)
        {
            const float Prog=ReplicatedState.ShieldPoseProgress;
            const FVector Fwd=Character->GetActorForwardVector().GetSafeNormal2D(SMALL_NUMBER,FVector::ForwardVector);
            const float HalfH=Character->GetSimpleCollisionHalfHeight();
            if(Prog>=.05f&&Prog<.21f&&!bRemoteShieldChargePrepSent)
            {
                bRemoteShieldChargePrepSent=true;
                if(ShieldFX) ShieldFX->EmitShieldChargePrep(Loc,Fwd,Loc.Z-HalfH,nullptr);
                if(ShieldAudio) ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::GuardBrace,Loc,true,0.80f,1.0f);
            }
            else if(Prog>=.21f&&Prog<.69f&&LastRemoteShieldFxMode!=8)
            {
                LastRemoteShieldFxMode=8;
                if(ShieldFX) RemoteShieldChargeWakeSlot=ShieldFX->BeginShieldChargeWake(Character.Get(),Fwd,HalfH,nullptr,false);
                if(ShieldAudio) ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::ChargeLaunch,Loc,true,0.96f,1.0f);
            }
            else if(Prog>=.69f&&RemoteShieldChargeWakeSlot!=INDEX_NONE)
            {
                if(ShieldFX) ShieldFX->EndShieldChargeWake(RemoteShieldChargeWakeSlot,false);
                RemoteShieldChargeWakeSlot=INDEX_NONE;
                if(ShieldAudio) ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::ChargeBrake,Loc,true,0.85f,1.0f);
            }
        }
        else if(PoseMode!=7&&PoseMode!=8)
        {
            if(ShieldAudio&&PoseMode!=LastRemoteShieldFxMode)
            {
                if(PoseMode==3&&LastRemoteShieldFxMode!=4)
                    ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::GuardBrace,Loc,true,0.76f,1.0f);
                else if(PoseMode==5)
                    ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::GuardBreak,Loc,true,0.92f,1.0f);
                else if(PoseMode==6)
                    ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::Whoosh,Loc,true,0.80f,1.0f);
                else if(PoseMode==10)
                    ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::Whoosh,Loc,true,0.96f,1.04f);
                else if(PoseMode==11)
                    ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::GuardBrace,Loc,true,0.92f,0.94f);
                else if(PoseMode==10)
                    ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::Whoosh,Loc,true,0.96f,1.04f);
                else if(PoseMode==11)
                    ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::GuardBrace,Loc,true,0.92f,0.94f);
            }
            LastRemoteShieldFxMode=PoseMode;
        }
    }
    // The owner-view whirlwind uses the actual world blade after this frame's
    // hand pose is finalized, alongside the other post-pose weapon effects.
    if(Character.IsValid()&&Character->IsLocallyControlled()&&IsThirdPersonViewEnabled())
    {
        auto* Kukri=Character->FindComponentByClass<UKukriWeaponComponent>();
        if(Kukri&&Kukri->SkillRift==EKukriSkillRift::Whirlwind&&Kukri->bWhirlwind)
        {
            if(Kukri->IsDual())
            {
                if(Kukri->SkillRiftVisual)Kukri->SkillRiftVisual->SetVisibility(false);
            }
            else
            {
                bool Found=false;
                for(const auto& Binding:MotionBindings)
                {
                    const auto& W=Binding.Definition;
                    if(Kukri->bStaffOffhandWhirlwind)
                    {if(W.AttachHand!=1||W.ItemInstance!=Kukri->Shot.ItemInstance)continue;}
                    // Lone off-hand blade: the body blade is the acting weapon but hangs on hand_l.
                    else if(W.bLoneBlade)
                    {if(W.PoseFamily!=TEXT("Kukri")||W.ItemInstance!=Kukri->InstanceId)continue;}
                    else if(W.PoseFamily!=TEXT("Kukri")||W.AttachHand!=0||W.ItemInstance!=Kukri->InstanceId)continue;
                    auto* Blade=Binding.Static.Get();
                    if(!Blade||!Blade->IsVisible()||Blade->bHiddenInGame||IsWorldWeaponStowed(Blade))break;
                    auto* Parent=Blade->GetAttachParent();if(!Parent)break;
                    const FTransform Knife=Blade->GetRelativeTransform()*Parent->GetSocketTransform(Blade->GetAttachSocketName(),RTS_World);
                    Kukri->UpdateWhirlwindRiftPose(Knife);Found=true;break;
                }
                if(!Found&&Kukri->SkillRiftVisual)Kukri->SkillRiftVisual->SetVisibility(false);
            }
        }
    }
    UpdateNativeBowContacts();
    UpdateBowMagic();
    if(!QueuedWorldDiscards)return;
    if(GetBodyMesh())GetBodyMesh()->UpdateChildTransforms();
    for(int32 I=0;I<3;++I)if(QueuedWorldDiscards&(1<<I))
        ReleaseConsumable(I,I==2?FVector(80,-140,160):bQueuedBottleDrop?FVector(40,-40,-50):FVector(540,-360,190),I==2?2.5f:bQueuedBottleDrop?5.f:7.f);
    QueuedWorldDiscards=0;
}
void UFPSPlayerBodyComponent::ReleaseConsumable(int32 Index,const FVector& Velocity,float Lifetime)
{
    if(Character.IsValid()&&Character->IsLocallyControlled()&&!IsThirdPersonViewEnabled())return;
    auto* Part=ConsumableParts.IsValidIndex(Index)?ConsumableParts[Index].Get():nullptr;if(!Part||!Part->GetStaticMesh())return;
    FActorSpawnParameters Params;Params.Owner=GetOwner();Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Prop=GetWorld()->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(),Part->GetComponentTransform(),Params);if(!Prop)return;
    auto* Mesh=Prop->GetStaticMeshComponent();Mesh->SetMobility(EComponentMobility::Movable);Mesh->SetStaticMesh(Part->GetStaticMesh());
    for(int32 M=0;M<Part->GetNumMaterials();++M)Mesh->SetMaterial(M,Part->GetMaterial(M));
    Mesh->SetCanEverAffectNavigation(false);Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Mesh->SetCollisionObjectType(ECC_PhysicsBody);Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    Mesh->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);Mesh->SetCollisionResponseToChannel(ECC_WorldDynamic,ECR_Block);
    Mesh->IgnoreActorWhenMoving(GetOwner(),true);Mesh->SetSimulatePhysics(true);
    Mesh->SetPhysicsLinearVelocity(GetOwner()->GetActorQuat().RotateVector(Velocity));
    Mesh->SetPhysicsAngularVelocityInDegrees(GetOwner()->GetActorQuat().RotateVector(FVector(-210,360,180)));
    Prop->SetLifeSpan(Lifetime);
}
void UFPSPlayerBodyComponent::ClearMotion()
{
    if(GetBodyMesh()&&BodyPoseFinalizedHandle.IsValid())GetBodyMesh()->UnregisterOnBoneTransformsFinalizedDelegate(BodyPoseFinalizedHandle);
    CreateConsumable(NAME_None);MotionBindings.Reset();MotionMaps.Reset();
    if(WorldStaffLight){WorldStaffLight->DestroyComponent();WorldStaffLight=nullptr;}WorldStaffMaterials.Reset();
}
