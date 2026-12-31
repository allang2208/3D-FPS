#include "BowWeaponComponent.h"
#include "../../Combat/BasicScrollEffects.h"
#include "BowMountainEchoComponent.h"
#include "BowCadenceComponent.h"
#include "../../Skills/FPSMagicArrowRainComponent.h"
#include "../../Skills/FPSElementalArrowComponent.h"
#include "../../Skills/FPSIlluminationArrowComponent.h"
#include "../../Characters/FPSComponentVisibility.h"
#include "../../Skills/LightningHasteSpeed.h"
#include "../../Combat/RangedAttackQuery.h"
#include "BowArrow.h"
#include "../../Characters/FPSPlayerBodyComponent.h"
#include "BowArmsMeshComponent.h"
#include "BowPartComponent.h"
#include "BowScopeOptics.h"
#include "BowQuickCombatMotion.h"
#include "BowStats.h"
#include "AuroraBeamVisual.h"
#include "FrontierBowApexAssets.h"
#include "../../Skills/FPSQuickCombatComponent.h"
#include "../../Skills/FPSFireballComponent.h"
#include "../../Movement/FPSDoorPushComponent.h"
#include "../../Items/FPSPotionUseComponent.h"
#include "../WeaponStatEvaluation.h"
#include "../GunsmithSystem.h"
#include "../../FPSGAMECharacter.h"
#include "../../FPSGAMEPlayerController.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../UI/ColdSteelInventoryTypes.h"
#include "../../UI/ColdSteelPickup.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Building/VoxelBuildComponent.h"
#include "../../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundBase.h"

#include "BowWeaponPrivate.h"
using namespace BowWeaponPrivate;
void UBowWeaponComponent::InitializePresentation()
{
    if(Pivot)return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    auto* World = GetWorld();
    auto* GameInstance = World ? World->GetGameInstance() : nullptr;
    // 预览世界也会报 standalone，但没有玩家库存，会在别的 pawn 生成时收到 BeginPlay。
    if (!Pawn || !GameInstance || (World->WorldType != EWorldType::Game && World->WorldType != EWorldType::PIE)
        || (!Pawn->HasAuthority() && !Pawn->IsLocallyControlled()))
    {
        SetComponentTickEnabled(false);
        return;
    }
    Character = Pawn;
    AddTickPrerequisiteActor(Pawn);
    Camera = Pawn->FindComponentByClass<UCameraComponent>();
    Optics = NewObject<UBowScopeOptics>(this);
    Pivot = NewObject<USceneComponent>(Pawn, TEXT("BowPivot"));
    Pawn->AddInstanceComponent(Pivot);
    Pivot->SetupAttachment(Camera);
    Pivot->RegisterComponent();

    // 占位几何不在这里管：部件与箭各自兜底（引擎圆柱／圆锥）。
    // 弓体、弓弦、弦上箭拆成三个独立部件：各自一个挂点 + 自己的网格／细杆。
    // 改造系统之后只按槽名写数据键，不必再碰状态机与弹道。
    auto MakePart = [&](const TCHAR* Slot, USceneComponent* Parent, int32 Rods)
    {
        const FName Key(Slot);
        auto* Component = NewObject<UBowPartComponent>(Pawn,
            *FString::Printf(TEXT("BowPart_%s"), Slot));
        Component->InitializeAsPart(Pawn, Key, Parent);
        Parts.Add(Key, Component);
        TArray<int32>& Handles = PartRods.FindOrAdd(Key);
        for (int32 Index = Handles.Num(); Index < Rods; ++Index)
            Handles.Add(Component->AddRod(*FString::Printf(TEXT("%sRod%d"), Slot, Index)));
        return Component;
    };
    auto* Riser = MakePart(SlotRiser, Pivot, 0);
    MakePart(SlotString, Riser, 2);
    MakePart(SlotArrow, Riser, 1);

    Viewmodel = NewObject<UBowArmsMeshComponent>(Pawn, TEXT("BowHands"));
    Viewmodel->PresentationOwner = this;
    Pawn->AddInstanceComponent(Viewmodel);
    Viewmodel->SetupAttachment(Pivot);
    Viewmodel->SetRelativeRotation(ArmsRotation);
    Viewmodel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Viewmodel->SetCanEverAffectNavigation(false);
    Viewmodel->SetCastShadow(false);
    Viewmodel->SetOnlyOwnerSee(true);
    Viewmodel->SetVisibleInRayTracing(false);
    Viewmodel->SetAffectDynamicIndirectLighting(false);
    Viewmodel->SetAffectDistanceFieldLighting(false);
    Viewmodel->bReceivesDecals = false;
    Viewmodel->SetBoundsScale(5.f);
    Viewmodel->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    // 没有 AnimBP：手臂序列由本组件按动作时钟单节点播放（与采集工具一致）。
    Viewmodel->PrimaryComponentTick.bStartWithTickEnabled = false;
    Viewmodel->RegisterComponent();
    Viewmodel->SetComponentTickEnabled(false);
    Viewmodel->SetVisibility(false);
    // Only the isolated authoring fixture needs free gear. A missing bow in
    // gameplay can mean a new character, a transfer, a sale or a dropped item.
    if(Pawn->IsLocallyControlled())
        if(auto* Profile=GameInstance->GetSubsystem<UColdSteelStatusModel>();Profile&&Profile->IsAudit())Profile->GrantBow();
}

void UBowWeaponComponent::RefreshEquipment(UColdSteelStatusModel* Profile)
{
    if(auto* Echo=GetOwner()->FindComponentByClass<UBowMountainEchoComponent>())Echo->RefreshEquipment(Profile);
    if(auto* Cadence=GetOwner()->FindComponentByClass<UBowCadenceComponent>())Cadence->RefreshEquipment(Profile);
    if(!Character.IsValid())Character=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Character.IsValid()||(!Character->HasAuthority()&&!Character->IsLocallyControlled()))return;
    // Authority needs equipped assets/parts for the replicated world bow, but
    // never runs the remote owner's first-person input or ammo clock.
    if(!Pivot&&(!Profile||!Profile->ActiveBow()))return;
    InitializePresentation();SetComponentTickEnabled(Character->IsLocallyControlled());
    if (!Part(SlotRiser) || !Pivot) return;
    const auto* Item = Profile ? Profile->ActiveBow() : nullptr;
    const FString NewId = Item ? Item->InstanceId : FString();
    if(NewId!=InstanceId){ClearPerfectSpeedPending();LastReleasedDrawId.Invalidate();}
    if(const auto* Health=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
        {ClearPerfectSpeedPending();LastReleasedDrawId.Invalidate();}
    const FString NewArrow = Item ? Profile->AmmoDefinitionFor(*Item) : FString();
    const bool bArrowTypeChanged=ArrowId!=NewArrow;
    // LoadedAmmoType lives outside Item.Data. A type-only change must invalidate
    // the nocked reservation without unloading the same hands and bow assets.
    if (NewId == InstanceId && bArrowTypeChanged)
    {
        CancelAction();
        bArrowNocked = false;
    }
    ArrowId = NewArrow;
    const uint32 DataHash = Item ? GetTypeHash(Item->Data) : 0u;
    if (NewId == InstanceId && DataHash == EquippedDataHash && !bArrowTypeChanged) return;
    FColdSteelItem Resolved;
    if(Item)
    {
        auto* G=GetWorld()->GetGameInstance()->GetSubsystem<UGunsmithSystem>();
        Resolved=G?G->ResolveBowVisual(*Item):*Item;Item=&Resolved;
    }
    // 同一实例、资源集合没变（只改数值或部件参数）：保留已加载视模，只重算，手上不闪帧。
    // 改造系统换的是部件网格时签名会变，才走下面的重新加载。
    const FString NewSignature = Item ? PresentationSignature(Item) : FString();
    // All compatible arrow meshes were preloaded with this bow. A wheel change
    // only replaces the arrow; hands, aim transition and carry pose stay loaded.
    if(NewId==InstanceId&&Item&&bArrowTypeChanged&&DataHash==EquippedDataHash&&bPresentationReady)
    {
        const FSoftObjectPath ArrowPath(ColdSteelInventory::Text(*Item,TEXT("bow_part_arrow_mesh")));
        if(auto* Mesh=Cast<UStaticMesh>(ArrowPath.ResolveObject()))if(auto* ArrowPart=Part(SlotArrow))
        {
            ArrowPart->SetMesh(Mesh);
            PendingPartMeshes.Add(SlotArrow,ArrowPath);
            EquippedSignature=NewSignature;
            return;
        }
    }
    if (NewId == InstanceId && Item && NewSignature == EquippedSignature)
    {
        EquippedDataHash = DataHash;
        ApplyNumbers(Item);
        if(Profile){const float AimTime=float(Profile->BowADSTimeMultiplier());AimInSeconds*=AimTime;AimOutSeconds*=AimTime;}
        ApplyParts(Item);
        return;
    }
    CancelAction();
    InstanceId = NewId;
    CastTransferAlpha=0.f;Viewmodel->CastTransfer=0.f;Viewmodel->ClearLeftReturn();
    EquippedDataHash = DataHash;
    EquippedSignature = NewSignature;
    EquippedDefinition.Reset();
    DisplayName.Reset();
    Feedback.Reset();
    for (auto& Pair : Parts)
    {
        if (!Pair.Value) continue;
        Pair.Value->SetMesh(nullptr);
        Pair.Value->SetPartVisible(false);
    }
    Viewmodel->SetSkeletalMesh(nullptr);
    Viewmodel->SetVisibility(false);
    Animations.Reset();
    ArrowHeadMesh = nullptr;
    DrawSound = ReleaseSound = NockSound = TakeArrowSound = nullptr;
    EquipFirstSound = EquipSound = InspectSound = MeleeSound = nullptr;
    CurrentClip = NAME_None;
    bCurrentClipLoops=false;
    bUsesArms = false;
    bApexMotion = false;
    bFirstEquipActive = false;
    bEquipFirstAutoNock = false;
    bPresentationReady = false;
    bHasGripMarker = bHasNockMarker = false;
    bHasRightHandBone = false;
    bArrowNocked = false;
    VisualTime = 0.f;
    GaitPhase = GaitWeight = GaitWeightVelocity = SprintBlend = SprintBlendVelocity = 0.f;
    TravelSpeed = TravelSpeedVelocity = TurnFollow = TurnFollowVelocity = 0.f;
    TravelDirection = TravelDirectionVelocity = CarryOffset = FVector::ZeroVector;
    CarryRotation = FRotator::ZeroRotator;
    bHaveViewYaw = false;
    Viewmodel->SetLocomotion(nullptr, nullptr, 0.f, 0.f, 0.f, false, BraceNockCM);
    Viewmodel->SetAdsPose(nullptr, 0.f, false, 0.f);
    AimProgress = CrouchProgress = 0.f;
    AimVelocity = AimSegmentStart = AimSegmentVelocity = 0.f;
    AimSegmentElapsed = AimSegmentDuration = 0.f;
    bAimBlendTarget = bAimBraking = false;
    MoveSpread = AirSpread = ShotBloom = 0.f;
    HipAimProgress = 0.f;
    Pivot->SetRelativeTransform(FTransform::Identity);
    if (LoadHandle)
    {
        LoadHandle->CancelHandle();
        LoadHandle.Reset();
    }
    if (!Item)
    {
        OpticalSelectionKey.Reset();
        OpticalMagnification = DisplayedOpticalMagnification = OpticalMinimum = OpticalMaximum = 1.f;
        bPeakwatchScope = false;
        if (Optics) Optics->Release(*this);
        Stage = EBowStage::Stowed;
        Elapsed = -1.f;
        // 卸下弓时丢弃待生效的完美节拍加速，避免长时间挂起后换回弓仍生效。
        bPerfectSpeedPending = false;
        for (auto& Pair : Parts) if (Pair.Value) Pair.Value->SetPartVisible(false);
        return;
    }
    EquippedDefinition = Item->Definition;
    DisplayName = ColdSteelInventory::Text(*Item, TEXT("name"));
    ApplyNumbers(Item);
    if(Profile){const float AimTime=float(Profile->BowADSTimeMultiplier());AimInSeconds*=AimTime;AimOutSeconds*=AimTime;}

    // 部件表先定下来（槽名、细杆条数、半径），再收集各槽资源做一次异步加载。
    ApplyParts(Item);
    const FSoftObjectPath ArmsPath(ColdSteelInventory::Text(*Item, TEXT("bow_viewmodel")));
    const FSoftObjectPath HeadPath(ColdSteelInventory::Text(*Item, TEXT("arrow_head_mesh")));
    const FString Prefix = ColdSteelInventory::Text(*Item, TEXT("bow_animation_prefix"));
    const FString GaitPrefix = ColdSteelInventory::Text(*Item, TEXT("bow_locomotion_prefix"));
    const FString QuickClip = ColdSteelInventory::Text(*Item, TEXT("bow_quick_combat_animation"));
    const FSoftObjectPath QuickPath(QuickClip.IsEmpty() ? FString(BowQuickCombatMotion::Asset) : QuickClip);
    bUsesArms = !ArmsPath.IsNull();
    const bool bWantApex = bUsesArms && FrontierBowApexAssets::SupportsDefinition(EquippedDefinition)
        && ArmsPath.ToString().Contains(TEXT("SK_FrontierBow_Apex_Manny"));
    const bool bDedicatedServer = (GetWorld() && GetWorld()->GetNetMode() == NM_DedicatedServer) || IsRunningDedicatedServer();
    const bool bLocalViewmodel = !bDedicatedServer && Character.IsValid() && Character->IsLocallyControlled();
    TArray<FSoftObjectPath> Paths;
    if(ColdSteelBow::AuroraRiser(Profile,Item))
    {
        Paths.Emplace(AuroraBeamVisual::MaterialPath);
        Paths.Emplace(AuroraBeamVisual::Cylinder);
        Paths.Emplace(AuroraBeamVisual::Sphere);
    }
    for (const auto& Pair : PendingPartMeshes) if (!Pair.Value.IsNull()) Paths.Add(Pair.Value);
    for (const auto& Pair : PendingPartMaterials) if (!Pair.Value.IsNull()) Paths.Add(Pair.Value);
    // Retained by LoadHandle until unequip; switching ammo requires no blocking load.
    if(Profile)for(const auto& Ammo:Profile->AmmoCatalog())
        if(Ammo.Enabled&&Ammo.Group==TEXT("arrow")&&!Ammo.ProjectileMesh.IsEmpty())Paths.AddUnique(FSoftObjectPath(Ammo.ProjectileMesh));
    if (bUsesArms)
    {
        Paths.Add(ArmsPath);
        Paths.Add(QuickPath);
        for (const TCHAR* Clip : { ClipIdle, ClipDraw, ClipHold, ClipRelease, ClipNock, TEXT("Ready"), TEXT("Equip"), TEXT("Run") })
            Paths.Add(BowAssetPath(Prefix, Clip));
        for (const TCHAR* Key : NockKeys)
        {
            const FSoftObjectPath Path(ColdSteelInventory::Text(*Item, Key));
            if (!Path.IsNull()) Paths.AddUnique(Path);
        }
        if (!GaitPrefix.IsEmpty())
            for (const TCHAR* Role : GaitRoles) Paths.AddUnique(BowAssetPath(GaitPrefix, Role));
        if (bWantApex)
        {
            for (const TCHAR* ExtraRole : FrontierBowApexAssets::AllClipRoles())
            {
                if (!bLocalViewmodel && FCString::Strncmp(ExtraRole, TEXT("Ads"), 3) == 0) continue;
                Paths.AddUnique(FSoftObjectPath(FrontierBowApexAssets::AnimationPathFor(EquippedDefinition, ExtraRole)));
            }
            if (!bDedicatedServer)
            {
                for (const TCHAR* SKey : { TEXT("EquipFirst"), TEXT("Equip"), TEXT("Inspect"), TEXT("Melee") })
                    Paths.AddUnique(FSoftObjectPath(FrontierBowApexAssets::SoundPath(SKey)));
            }
        }
    }
    if (!HeadPath.IsNull()) Paths.Add(HeadPath);
    if (!bDedicatedServer)
    {
        for (const TCHAR* Key : { TEXT("bow_draw_sound"), TEXT("bow_release_sound"), TEXT("bow_nock_sound"), TEXT("bow_take_arrow_sound") })
        {
            const FSoftObjectPath Sound(ColdSteelInventory::Text(*Item, Key));
            if (!Sound.IsNull()) Paths.Add(Sound);
        }
        // This handle retains the selected skill sound until unequip; never load on release.
        Paths.AddUnique(PiercingReleaseSoundPath());
    }
    LoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,
        FStreamableDelegate::CreateWeakLambda(this, [this, Prefix, GaitPrefix, ArmsPath, HeadPath, QuickPath, bWantApex, bDedicatedServer, bLocalViewmodel, NewId, NewSignature, Resolved, OwnerProfile=TWeakObjectPtr<UColdSteelStatusModel>(Profile)]()
        {
            auto* LiveProfile = OwnerProfile.Get();
            const auto* LiveItem = LiveProfile ? LiveProfile->ActiveBow() : nullptr;
            if (!LiveItem || LiveItem->InstanceId != NewId || InstanceId != NewId || EquippedSignature != NewSignature) return;
            const auto* Item=&Resolved;
            // 每个部件自己认领网格与材质覆盖：换弓臂／换弦／换箭台都只是改数据键。
            for (const auto& Pair : Parts)
            {
                UBowPartComponent* Component = Pair.Value;
                if (!Component) continue;
                UObject* MeshAsset = PendingPartMeshes.FindRef(Pair.Key).ResolveObject();
                if (auto* Skeletal = Cast<USkeletalMesh>(MeshAsset))
                    Component->SetSkeletalMesh(Skeletal, Pair.Key == SlotString && EquippedDefinition == TEXT("bow_frontier_compound"));
                else Component->SetMesh(Cast<UStaticMesh>(MeshAsset));
                if (auto* Material = Cast<UMaterialInterface>(PendingPartMaterials.FindRef(Pair.Key).ResolveObject()))
                {
                    // 本包的弦是烘进网格的直线：填上槽名 + 隐形材质后，用组件级材质覆盖消掉它，
                    // 只留程序化的两段弦跟手走。覆盖在组件上，不动资产本身。
                    const FString HideSlot = ColdSteelInventory::Text(*Item, *PartKey(Pair.Key, TEXT("hide_slot")));
                    UBowPartComponent* Target = Pair.Key == SlotString && !HideSlot.IsEmpty() ? Part(SlotRiser) : Component;
                    if (Target) Target->SetMaterialOverride(HideSlot, Material);
                }
            }
            ArrowHeadMesh = Cast<UStaticMesh>(HeadPath.ResolveObject());
            if (bUsesArms)
            {
                auto* Mesh = Cast<USkeletalMesh>(ArmsPath.ResolveObject());
                Viewmodel->SetSkeletalMesh(Mesh);
                const auto* Skeleton = Mesh ? Mesh->GetSkeleton() : nullptr;
                // 5.8 的 USkeleton 不再直接暴露 GetRefSkeleton，用组件级 socket／骨骼查询。
                bHasRightHandBone = Skeleton && Viewmodel->DoesSocketExist(FName(TEXT("hand_r")));
                bHasGripMarker = Skeleton && Viewmodel->DoesSocketExist(TEXT("bow_grip"));
                bHasNockMarker = Skeleton && Viewmodel->DoesSocketExist(TEXT("bow_nock"));
                for (const TCHAR* Clip : { ClipIdle, ClipDraw, ClipHold, ClipRelease, ClipNock, TEXT("Ready"), TEXT("Equip"), TEXT("Run") })
                    Animations.Add(FName(Clip), Cast<UAnimSequence>(BowAssetPath(Prefix, Clip).ResolveObject()));
                Animations.Add(TEXT("QuickCombat"), Cast<UAnimSequence>(QuickPath.ResolveObject()));
                for (int32 I = 0; I < UE_ARRAY_COUNT(NockKeys); ++I)
                    if (auto* Clip = Cast<UAnimSequence>(FSoftObjectPath(ColdSteelInventory::Text(*Item, NockKeys[I])).ResolveObject()))
                        Animations.Add(NockRoles[I], Clip);
                if (!GaitPrefix.IsEmpty())
                    for (const TCHAR* Role : GaitRoles)
                        if (auto* Clip = Cast<UAnimSequence>(BowAssetPath(GaitPrefix, Role).ResolveObject()))
                            Animations.Add(Role, Clip);
                if (bWantApex)
                {
                    for (const TCHAR* ExtraRole : FrontierBowApexAssets::AllClipRoles())
                    {
                        if (!bLocalViewmodel && FCString::Strncmp(ExtraRole, TEXT("Ads"), 3) == 0) continue;
                        if (auto* Clip = Cast<UAnimSequence>(FSoftObjectPath(FrontierBowApexAssets::AnimationPathFor(EquippedDefinition, ExtraRole)).ResolveObject()))
                            Animations.Add(FName(ExtraRole), Clip);
                    }
                }
            }
            if (!bDedicatedServer)
            {
                DrawSound = Cast<USoundBase>(FSoftObjectPath(ColdSteelInventory::Text(*Item, TEXT("bow_draw_sound"))).ResolveObject());
                ReleaseSound = Cast<USoundBase>(FSoftObjectPath(ColdSteelInventory::Text(*Item, TEXT("bow_release_sound"))).ResolveObject());
                NockSound = Cast<USoundBase>(FSoftObjectPath(ColdSteelInventory::Text(*Item, TEXT("bow_nock_sound"))).ResolveObject());
                TakeArrowSound = Cast<USoundBase>(FSoftObjectPath(ColdSteelInventory::Text(*Item, TEXT("bow_take_arrow_sound"))).ResolveObject());
                if (bWantApex)
                {
                    EquipFirstSound = Cast<USoundBase>(FSoftObjectPath(FrontierBowApexAssets::SoundPath(TEXT("EquipFirst"))).ResolveObject());
                    EquipSound = Cast<USoundBase>(FSoftObjectPath(FrontierBowApexAssets::SoundPath(TEXT("Equip"))).ResolveObject());
                    InspectSound = Cast<USoundBase>(FSoftObjectPath(FrontierBowApexAssets::SoundPath(TEXT("Inspect"))).ResolveObject());
                    MeleeSound = Cast<USoundBase>(FSoftObjectPath(FrontierBowApexAssets::SoundPath(TEXT("Melee"))).ResolveObject());
                }
            }
            auto* Riser = Part(SlotRiser);
            const bool bReady = Riser && Riser->HasMesh() && (!bUsesArms ||
                (Viewmodel->GetSkeletalMeshAsset() && Animations.FindRef(ClipIdle) && Animations.FindRef(ClipDraw)
                 && Animations.FindRef(ClipNock) && Animations.FindRef(ClipRelease)));
            bApexMotion = bReady && bWantApex && Animations.FindRef(TEXT("EquipFirst")) != nullptr;
            bPresentationReady = bReady;
            Feedback = bReady ? FString()
                              : TEXT("弓模型未加载完成，重新装备试试");
            FeedbackSeconds = bReady ? 0.f : 3.f;
            if(bReady)
            {
                if(Character->IsLocallyControlled())
                {
                    bool bPlayFirst = false;
                    if (bApexMotion && !NewId.IsEmpty() && !Character->MW19FirstEquippedInstances.Contains(NewId))
                    {
                        Character->MW19FirstEquippedInstances.Add(NewId);
                        bPlayFirst = true;
                    }
                    bFirstEquipActive = bPlayFirst;
                    bEquipFirstAutoNock = bPlayFirst && (ArrowsInPouch() > 0 || Character->HasInfiniteReserveAmmoFor(ArrowId));
                    SetStage(EBowStage::Equip, bPlayFirst ? FrontierBowApexAssets::EquipFirstSeconds : EquipSeconds);
                    if (bApexMotion && !bDedicatedServer)
                        PlayHandlingSound(bPlayFirst ? EquipFirstSound : EquipSound, 0.72f);
                }
                else {Stage=EBowStage::Ready;Elapsed=0.f;PlayClip(ClipIdle,0.f,true);}
                if(auto* Body=Character->FindComponentByClass<UFPSPlayerBodyComponent>())Body->RefreshEquipment();
            }
        }));
}

void UBowWeaponComponent::ApplyNumbers(const FColdSteelItem* Item)
{
    const auto* G=GetWorld()->GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    const auto Mods=G?G->Calculate(Item->Definition,G->Installed(*Item)).Bow:FGunsmithStats::FBowModifiers();
    auto Number = [&](const TCHAR* Key, float Default)
    { return static_cast<float>(ColdSteelInventory::Number(*Item, Key, Default)); };
    const auto* Profile = Character.IsValid()&&Character->GetNetShadowProfile()
        ? Character->GetNetShadowProfile() : GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!IsDrawing())
        DrawSeconds = FMath::Max(.3f, float(ColdSteelWeaponStats::Interval(Item, Profile, Number(TEXT("draw_seconds"), 1.4f))));
    ReleaseSeconds = FMath::Max(.08f, Number(TEXT("release_seconds"), .3f));
    RecoverSeconds = FMath::Max(.08f, Number(TEXT("recover_seconds"), .34f));
    EquipSeconds = FMath::Max(.1f, Number(TEXT("equip_seconds"), .45f));
    BaseDrawEntrySeconds = FMath::Max(.01f, Number(TEXT("bow_draw_entry_seconds"), .2f));
    if (Stage != EBowStage::DrawEntry)
        DrawEntrySeconds = BaseDrawEntrySeconds;
    NockContactFraction = FMath::Clamp(Number(TEXT("nock_contact_fraction"), .82f), 0.f, 1.f);
    bNockKeepsDrawPose = Number(TEXT("bow_nock_keeps_draw_pose"), 0.f) > .5f;
    TakeArrowContactFraction = FMath::Clamp(Number(TEXT("nock_take_fraction"), .28f), 0.f, NockContactFraction);
    bOriginalAudioSpeed = Number(TEXT("bow_audio_original_speed"), 0.f) > .5f;
    bNockHasCarryAxis = !ColdSteelInventory::Text(*Item, TEXT("bow_nock_animation")).IsEmpty();
    FlexDistribution = FMath::Clamp(Number(TEXT("bow_flex_distribution"), 1.15f), .5f, 2.f);
    StringReturnSeconds = FMath::Clamp(Number(TEXT("bow_release_return_seconds"), .032f), .025f, .04f);
    RingSeconds = FMath::Clamp(Number(TEXT("bow_release_ring_seconds"), .17f), .12f, .2f);
    FeedbackScale = FMath::Clamp(Number(TEXT("bow_feedback_scale"), 1.f), .5f, 1.5f);
    DrawCurve.Reset();
    TArray<FString> CurveText;
    ColdSteelInventory::Text(*Item, TEXT("draw_curve")).ParseIntoArray(CurveText, TEXT(","), true);
    for (const FString& Value : CurveText) DrawCurve.Add(FMath::Clamp(FCString::Atof(*Value), 0.f, 1.f));
    FullDamage = Number(TEXT("full_damage"), 69.f);
    FullSpeedCM = Number(TEXT("full_speed_cm"), 10000.f);
    MinSpeedRatio = FMath::Clamp(Number(TEXT("min_speed_ratio"), .35f), 0.f, 1.f);
    GravityCM = Number(TEXT("arrow_gravity_cm"), 980.f);
    RangeCM = Number(TEXT("range_cm"), 28000.f);
    StaminaCost = Number(TEXT("stamina_cost"), 3.f);
    ToughnessMultiplier = Number(TEXT("toughness_multiplier"), 0.f);
    LengthCM = Number(TEXT("bow_length_cm"), LengthCM);
    DepthCM = Number(TEXT("bow_depth_cm"), DepthCM);
    BowScale = Number(TEXT("bow_scale"), BowScale);
    // 旧平铺半径键作为回落；部件键 `bow_part_<槽名>_radius_cm` 在 ApplyParts 里覆盖。
    StringRadiusCM = Number(TEXT("string_radius_cm"), StringRadiusCM);
    ArrowRadiusCM = Number(TEXT("arrow_radius_cm"), ArrowRadiusCM);
    ArrowLengthCM = Number(TEXT("arrow_length_cm"), ArrowLengthCM);
    SwayAmplitudeCM = Number(TEXT("sway_amplitude_cm"), .9f);
    SteadySwayScale = FMath::Clamp(Number(TEXT("steady_sway_scale"), SteadySwayScale), 0.f, 1.f);
    AimInSeconds = FMath::Max(.01f, Number(TEXT("bow_ads_in_seconds"), .18f));
    AimOutSeconds = FMath::Max(.01f, Number(TEXT("bow_ads_out_seconds"), .16f));
    AimFOVScale = FMath::Clamp(Number(TEXT("bow_ads_fov_scale"), .9f), .5f, 1.f);
    const float DefaultPower = FMath::Clamp(Number(TEXT("bow_scope_magnification"), 1.f), 1.f, 6.f);
    OpticalMinimum = FMath::Clamp(Number(TEXT("bow_scope_min_magnification"), DefaultPower), 1.f, 6.f);
    OpticalMaximum = FMath::Clamp(Number(TEXT("bow_scope_max_magnification"), DefaultPower), OpticalMinimum, 6.f);
    const FString ScopeKey = Item->InstanceId + TEXT("|") + ColdSteelInventory::Text(*Item,TEXT("bow_part_sight_mesh"));
    OpticalMagnification = FMath::Clamp(ScopeKey==OpticalSelectionKey?OpticalMagnification:DefaultPower, OpticalMinimum, OpticalMaximum);
    if (ScopeKey != OpticalSelectionKey) DisplayedOpticalMagnification = OpticalMagnification;
    bPeakwatchScope = EquippedDefinition == TEXT("bow_woodsteel") && ScopeKey.Contains(TEXT("/SM_Highland_Peakwatch3to6.SM_Highland_Peakwatch3to6"));
    OpticalSelectionKey = ScopeKey;
    ScopeRingDegreesPerPower = Number(TEXT("bow_scope_ring_degrees_per_power"), 0.f);
    CrouchInSeconds = FMath::Max(.01f, Number(TEXT("bow_crouch_in_seconds"), .18f));
    CrouchOutSeconds = FMath::Max(.01f, Number(TEXT("bow_crouch_out_seconds"), .22f));
    CrouchCantDegrees = Number(TEXT("bow_crouch_cant_deg"), -55.f);
    HipSpread = FMath::Max(0.f, Number(TEXT("bow_hip_spread"), .04375f));
    MoveSpreadMax = FMath::Max(0.f, Number(TEXT("bow_move_spread"), .04f));
    AirSpreadMax = FMath::Max(0.f, Number(TEXT("bow_air_spread"), .05f));
    ShotSpreadStep = FMath::Max(0.f, Number(TEXT("bow_shot_spread"), .012f));
    SpreadRecovery = FMath::Max(0.f, Number(TEXT("bow_spread_recovery"), .06f));
    CrouchSpreadScale = FMath::Clamp(Number(TEXT("bow_crouch_spread_scale"), .7f), 0.f, 1.f);
    if (Stage != EBowStage::Nocking)
        NockSeconds = FMath::Max(.12f, Number(TEXT("nock_seconds"), .68f))*Mods.Nock
            / float(ColdSteelBow::NockSpeedMultiplier(Profile));
    FullDamage*=Mods.Damage*Mods.ShotDamage*Mods.PhysicalDamage;RangeCM*=Mods.Range*ColdSteelBasicScrolls::RangeMultiplier(*Item);
    FullSpeedCM*=Mods.Speed;StaminaCost*=Mods.Stamina;SwayAmplitudeCM*=Mods.Sway;
    HipSpread*=Mods.Spread;MoveSpreadMax*=Mods.Spread;AirSpreadMax*=Mods.Spread;
    ShotSpreadStep*=Mods.Spread;SpreadRecovery*=Mods.Spread;
    AimInSeconds*=Mods.ADS;AimOutSeconds*=Mods.ADS;
    ReadVector3(Item, TEXT("bow_hip_offset_cm"), HipOffsetCM);
    ReadVector3(Item, TEXT("bow_ads_rest_cm"), AimRestLocationCM);
    bHasAimSight = ReadVector3(Item, TEXT("bow_ads_sight_cm"), AimSightPointCM);
    AimSightDistanceCM = FMath::Max(30.f, Number(TEXT("bow_ads_sight_distance_cm"), 78.f));
    ReadVector3(Item, TEXT("bow_crouch_offset_cm"), CrouchOffsetCM);
    ReadVector3(Item, TEXT("nock_upper_cm"), UpperTipCM);
    ReadVector3(Item, TEXT("nock_lower_cm"), LowerTipCM);
    ReadVector3(Item, TEXT("brace_nock_cm"), BraceNockCM);
    ReadVector3(Item, TEXT("draw_anchor_cm"), DrawAnchorCM);
    ReadVector3(Item, TEXT("arrow_rest_cm"), ArrowRestCM);
    ReadVector3(Item, TEXT("bow_location_cm"), BowLocationCM);
    ReadVector3(Item, TEXT("bow_grip_trim_cm"), GripTrimCM);
    FVector ReferenceBrace(-24.081,.123,1.5),ReferenceDraw(-52.581,.123,1.5);
    ReadVector3(Item,TEXT("bow_reference_brace_cm"),ReferenceBrace);
    ReadVector3(Item,TEXT("bow_reference_draw_cm"),ReferenceDraw);
    Viewmodel->SetContactFit(Number(TEXT("bow_fit_shared_contact"),0.f)>0.f,
        ReferenceBrace,ReferenceDraw,BraceNockCM,DrawAnchorCM);
    FVector Rotation;
    if (ReadVector3(Item, TEXT("bow_ads_rotation_deg"), Rotation))
        AimBowRotation = FRotator(Rotation.X, Rotation.Y, Rotation.Z);
    if (ReadVector3(Item, TEXT("bow_rotation_deg"), Rotation))
        BowRotation = FRotator(Rotation.X, Rotation.Y, Rotation.Z);
    // 原生 Bow 动画的相机空间变换；不沿用 M4 的组件旋转。
    if (ReadVector3(Item, TEXT("bow_arms_rotation_deg"), Rotation))
    {
        Viewmodel->SetRelativeRotation(FRotator(Rotation.X, Rotation.Y, Rotation.Z));
    }
}

FString UBowWeaponComponent::PartKey(FName Slot, const TCHAR* Suffix)
{
    return FString::Printf(TEXT("bow_part_%s_%s"), *Slot.ToString(), Suffix);
}

UBowPartComponent* UBowWeaponComponent::Part(FName Slot) const
{
    const auto* Found = Parts.Find(Slot);
    return Found ? Found->Get() : nullptr;
}

UBowPartComponent* UBowWeaponComponent::FindPart(FName Slot) const
{
    return Part(Slot);
}

TArray<FName> UBowWeaponComponent::PartSlots() const
{
    return SlotOrder;
}

FString UBowWeaponComponent::PartMeshPath(FName Slot) const
{
    const auto* Found = PendingPartMeshes.Find(Slot);
    return Found ? Found->ToString() : FString();
}

int32 UBowWeaponComponent::RodFor(FName Slot, int32 Index)
{
    UBowPartComponent* Component = Part(Slot);
    if (!Component) return INDEX_NONE;
    TArray<int32>& Handles = PartRods.FindOrAdd(Slot);
    while (Handles.Num() <= Index)
        Handles.Add(Component->AddRod(*FString::Printf(TEXT("%sRod%d"), *Slot.ToString(), Handles.Num())));
    return Handles.IsValidIndex(Index) ? Handles[Index] : INDEX_NONE;
}

float UBowWeaponComponent::AimVerticalFOV(float BaseFOV) const
{
    // Peakwatch magnifies only its physical lens, leaving the normal bow ADS view.
    if (IsScopeOpticalPresentationEnabled()) return BaseFOV * AimFOVScale;
    return OpticalAimVerticalFOV(BaseFOV);
}

float UBowWeaponComponent::OpticalAimVerticalFOV(float BaseFOV) const
{
    const float OnePowerFOV = BaseFOV * AimFOVScale;
    return FMath::RadiansToDegrees(2.f * FMath::Atan(
        FMath::Tan(FMath::DegreesToRadians(OnePowerFOV) * .5f) / DisplayedScopeMagnification()));
}

bool UBowWeaponComponent::IsScopeOpticalPresentationEnabled() const
{
    return IsEquipped() && bHasAimSight && bPeakwatchScope && UBowScopeOptics::Enabled();
}

void UBowWeaponComponent::UpdateScopeCamera()
{
    if (Optics) Optics->UpdateCamera(*this);
}

bool UBowWeaponComponent::AdjustScopeMagnification(float Delta)
{
    if(!IsAimHeld()||!CanUse(true,true)||!bHasAimSight||OpticalMaximum<=OpticalMinimum)return false;
    OpticalMagnification=FMath::Clamp(OpticalMagnification+Delta,OpticalMinimum,OpticalMaximum);
    // Consume scroll at either limit too, so it cannot also switch equipment.
    return true;
}

void UBowWeaponComponent::UpdateScopeRing()
{
    if(auto* Ring=Part(TEXT("sight_zoom")))
    {
        FRotator Rotation=ScopeRingRotation;
        Rotation.Roll+=(DisplayedOpticalMagnification-OpticalMinimum)*ScopeRingDegreesPerPower;
        Ring->SetMount(ScopeRingLocationCM,Rotation,ScopeRingScale);
    }
}

FString UBowWeaponComponent::PresentationSignature(const FColdSteelItem* Item) const
{
    FString Text = ColdSteelInventory::Text(*Item, TEXT("bow_viewmodel")) + TEXT("|")
        + ColdSteelInventory::Text(*Item, TEXT("bow_animation_prefix")) + TEXT("|")
        + ColdSteelInventory::Text(*Item, TEXT("bow_quick_combat_animation")) + TEXT("|")
        + ColdSteelInventory::Text(*Item, TEXT("arrow_head_mesh")) + TEXT("|")
        + ColdSteelInventory::Text(*Item, TEXT("arrow_ammo")) + TEXT("|");
    for (const TCHAR* Key : NockKeys) Text += ColdSteelInventory::Text(*Item, Key) + TEXT("|");
    Text += ColdSteelInventory::Text(*Item, TEXT("bow_locomotion_prefix")) + TEXT("|");
    for (const FName& Slot : BowSlotNames(ColdSteelInventory::Text(*Item, TEXT("bow_part_slots"))))
    {
        Text += Slot.ToString() + TEXT("=") + ColdSteelInventory::Text(*Item, *PartKey(Slot, TEXT("mesh")))
            + TEXT("/") + ColdSteelInventory::Text(*Item, *PartKey(Slot, TEXT("material")))
            + TEXT("/") + ColdSteelInventory::Text(*Item, *PartKey(Slot, TEXT("hide_slot"))) + TEXT(";");
    }
    // 旧平铺键也进签名：还没写部件键的表，改 `bow_mesh` 同样能触发表现代码的重载。
    Text += ColdSteelInventory::Text(*Item, TEXT("bow_mesh")) + TEXT("/")
        + ColdSteelInventory::Text(*Item, TEXT("arrow_mesh"));
    for (const TCHAR* Key : { TEXT("bow_draw_sound"), TEXT("bow_release_sound"), TEXT("bow_nock_sound"), TEXT("bow_take_arrow_sound"), TEXT("bow_string_hidden_material") })
        Text += TEXT("|") + ColdSteelInventory::Text(*Item, Key);
    return Text;
}

void UBowWeaponComponent::CollectPartAssets(const FColdSteelItem* Item)
{
    PendingPartMeshes.Reset();
    PendingPartMaterials.Reset();
    for (const FName& Slot : SlotOrder)
    {
        // 每槽资源键：bow_part_<槽名>_mesh / _material；留空回落到旧平铺键。
        FSoftObjectPath Mesh(ColdSteelInventory::Text(*Item, *PartKey(Slot, TEXT("mesh"))));
        if (Mesh.IsNull())
        {
            if (Slot == SlotRiser) Mesh = FSoftObjectPath(ColdSteelInventory::Text(*Item, TEXT("bow_mesh")));
            else if (Slot == SlotArrow) Mesh = FSoftObjectPath(ColdSteelInventory::Text(*Item, TEXT("arrow_mesh")));
        }
        FSoftObjectPath Material(ColdSteelInventory::Text(*Item, *PartKey(Slot, TEXT("material"))));
        if (Material.IsNull() && Slot == SlotString)
            Material = FSoftObjectPath(ColdSteelInventory::Text(*Item, TEXT("bow_string_hidden_material")));
        PendingPartMeshes.Add(Slot, Mesh);
        PendingPartMaterials.Add(Slot, Material);
    }
}

void UBowWeaponComponent::ApplyParts(const FColdSteelItem* Item)
{
    SlotOrder = BowSlotNames(ColdSteelInventory::Text(*Item, TEXT("bow_part_slots")));
    auto* Riser = Part(SlotRiser);
    // 数据表新增的槽就地补建（挂在弓体下，共享它的局部坐标），改造系统不必重建组件。
    for (const FName& Slot : SlotOrder)
    {
        if (Part(Slot)) continue;
        auto* Component = NewObject<UBowPartComponent>(GetOwner(),
            *FString::Printf(TEXT("BowPart_%s"), *Slot.ToString()));
        Component->InitializeAsPart(GetOwner(), Slot, Riser);
        Parts.Add(Slot, Component);
    }
    auto Number = [&](const TCHAR* Key, float Default)
    { return static_cast<float>(ColdSteelInventory::Number(*Item, Key, Default)); };
    for (const FName& Slot : SlotOrder)
    {
        UBowPartComponent* Component = Part(Slot);
        if (!Component) continue;
        const int32 Rods = FMath::Max(0, static_cast<int32>(Number(*PartKey(Slot, TEXT("rods")),
            Slot == SlotString ? 2.f : Slot == SlotArrow ? 1.f : 0.f)));
        while (Component->RodCount() < Rods) RodFor(Slot, Component->RodCount());
        if (Slot != SlotRiser && Slot != SlotString && Slot != SlotArrow)
        {
            FVector Location = FVector::ZeroVector, Rotation = FVector::ZeroVector;
            ReadVector3(Item, *PartKey(Slot, TEXT("location_cm")), Location);
            ReadVector3(Item, *PartKey(Slot, TEXT("rotation_deg")), Rotation);
            Component->SetMount(Location, FRotator(Rotation.X, Rotation.Y, Rotation.Z),
                Number(*PartKey(Slot, TEXT("scale")), 1.f));
            if(Slot==TEXT("sight_zoom"))
            {
                ScopeRingLocationCM=Location;
                ScopeRingRotation=FRotator(Rotation.X,Rotation.Y,Rotation.Z);
                ScopeRingScale=Number(*PartKey(Slot,TEXT("scale")),1.f);
            }
        }
    }
    // 细杆粗细同样两键并存：新键优先，旧平铺键兜底。
    StringRadiusCM = Number(*PartKey(SlotString, TEXT("radius_cm")), StringRadiusCM);
    ArrowRadiusCM = Number(*PartKey(SlotArrow, TEXT("radius_cm")), ArrowRadiusCM);
    const float RiserPartScale = Number(*PartKey(SlotRiser, TEXT("scale")), 1.f);
    const bool bApexScale = FrontierBowApexAssets::SupportsDefinition(EquippedDefinition)
        && ColdSteelInventory::Text(*Item, TEXT("bow_viewmodel")).Contains(TEXT("SK_FrontierBow_Apex_Manny"));
    const float DefaultApexScale = EquippedDefinition == TEXT("bow_frontier_compound") ? 0.96f : 1.f;
    BowScale = bApexScale ? Number(TEXT("bow_scale"), DefaultApexScale) * RiserPartScale : Number(*PartKey(SlotRiser, TEXT("scale")), BowScale);
    if (Riser) Riser->SetRelativeScale3D(FVector(BowScale));
    for (auto& Pair : Parts) if (!SlotOrder.Contains(Pair.Key) && Pair.Value) Pair.Value->SetPartVisible(false);
    CollectPartAssets(Item);
    if (Optics) Optics->InvalidateAssembly(*this);
    UpdateScopeRing();
}
