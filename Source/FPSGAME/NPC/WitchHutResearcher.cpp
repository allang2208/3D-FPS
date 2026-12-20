#include "WitchHutResearcher.h"
#include "../WorldGeneration/WagonTransferMotion.h"
#include "../WorldGeneration/FPSWorkerHeadAppearance.h"
#include "../WorldGeneration/LumberMillTimberWagon.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"

namespace WitchHutResearcherAssets
{
    // Bespoke Female Field Researcher (Meshy 7.1 Multi-View Head + Kaitlin 342-bone metahuman_base_skel compatible rig + Normandy moss-green scholar outfit).
    const TCHAR* BodySK = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/SK_FemaleResearcher.SK_FemaleResearcher");

    const TCHAR* IdleAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_Idle.A_FemaleResearcher_Idle");
    const TCHAR* WalkAnim = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_9ba69c6234_J_MF_Unarmed_Walk_Fwd.K_9ba69c6234_J_MF_Unarmed_Walk_Fwd");
    const TCHAR* BrewCauldronAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_BrewCauldron.A_FemaleResearcher_BrewCauldron");
    const TCHAR* SortSpecimensAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_SortSpecimens.A_FemaleResearcher_SortSpecimens");
    const TCHAR* StudyScrollAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_StudyScroll.A_FemaleResearcher_StudyScroll");
    const TCHAR* CheckHerbRackAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_CheckHerbRack.A_FemaleResearcher_CheckHerbRack");
    const TCHAR* RideWagonAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonSit.A_FemaleResearcher_WagonSit");
    const TCHAR* SitTavernAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_TavernSit.A_FemaleResearcher_TavernSit");
    const TCHAR* BoardWagonLAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonBoard_L.A_FemaleResearcher_WagonBoard_L");
    const TCHAR* BoardWagonRAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonBoard_R.A_FemaleResearcher_WagonBoard_R");
    const TCHAR* AlightWagonLAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonAlight_L.A_FemaleResearcher_WagonAlight_L");
    const TCHAR* AlightWagonRAnim = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonAlight_R.A_FemaleResearcher_WagonAlight_R");

    const TCHAR* HerbPropSM = TEXT("/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistFlowerBunch.SM_HerbalistFlowerBunch");
    const TCHAR* FlaskPropSM = TEXT("/Game/Items/Consumables/PotionTiersV1/SM_Potion_Medium_Closed.SM_Potion_Medium_Closed");
    const TCHAR* ScrollPropSM = TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/medieval_scrolls/SM_xivoaca_tier_2/StaticMeshes/SM_WHQ_medieval_scrolls.SM_WHQ_medieval_scrolls");

    constexpr float MaxDrawDistCm = 11000.f;
    constexpr float WagonMinRenderDistCm = 9000.f;
    constexpr float FootHysteresisCm = 700.f;
    constexpr float WagonHysteresisCm = 1000.f;
}

static TAutoConsoleVariable<float> CVarResearcherRenderDistCm(
    TEXT("fps.Hills.ResearcherRenderDistCm"),
    4500.f,
    TEXT("Player-proximity render & animation playback radius (cm) for Witch's Hut Researcher on foot (<=0 disables proximity culling). Mounted wagon visibility automatically widens to 90 m."),
    ECVF_Default);

AWitchHutResearcher::AWitchHutResearcher()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    bAlwaysRelevant = true;
    SetReplicateMovement(true);
    SetCanBeDamaged(false);
    SetNetUpdateFrequency(6.f);

    Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Capsule"));
    Capsule->InitCapsuleSize(30.f, 88.f);
    Capsule->SetCollisionObjectType(ECC_WorldDynamic);
    Capsule->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Capsule->SetCollisionResponseToAllChannels(ECR_Ignore);
    Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Capsule->SetCanEverAffectNavigation(false);
    Capsule->SetGenerateOverlapEvents(false);
    SetRootComponent(Capsule);

    BodyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyMesh"));
    BodyMesh->SetupAttachment(Capsule);
    BodyMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -88.f), FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetReceivesDecals(false);
    BodyMesh->bComponentUseFixedSkelBounds = true;
    BodyMesh->SetBoundsScale(1.65f);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    BodyMesh->bEnableUpdateRateOptimizations = true;
    BodyMesh->LDMaxDrawDistance = WitchHutResearcherAssets::MaxDrawDistCm;

    auto MakeFollower = [&](const TCHAR* Name)
    {
        auto* Comp = CreateDefaultSubobject<USkeletalMeshComponent>(Name);
        Comp->SetupAttachment(BodyMesh);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetReceivesDecals(false);
        Comp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        Comp->bEnableUpdateRateOptimizations = true;
        Comp->LDMaxDrawDistance = WitchHutResearcherAssets::MaxDrawDistCm;
        return Comp;
    };

    HeadMesh = MakeFollower(TEXT("HeadMesh"));
    WorkwearMesh = MakeFollower(TEXT("WorkwearMesh"));

    HandPropMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HandPropMesh"));
    // Attach to hand_r socket only when BodySK is loaded (avoids GetSocketInfoByName log spam while unloaded).
    HandPropMesh->SetupAttachment(BodyMesh);
    HandPropMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HandPropMesh->SetGenerateOverlapEvents(false);
    HandPropMesh->SetCanEverAffectNavigation(false);
    HandPropMesh->SetReceivesDecals(false);
    HandPropMesh->LDMaxDrawDistance = WitchHutResearcherAssets::MaxDrawDistCm;
    HandPropMesh->SetVisibility(false);
}

void AWitchHutResearcher::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AWitchHutResearcher, ReplicatedAnimState);
    DOREPLIFETIME(AWitchHutResearcher, ReplicatedProp);
    DOREPLIFETIME(AWitchHutResearcher, ReplicatedMoveSpeed);
    DOREPLIFETIME(AWitchHutResearcher, ReplicatedWorkTempo);
    DOREPLIFETIME(AWitchHutResearcher, MountedWagon);
    DOREPLIFETIME(AWitchHutResearcher, ReplicatedTransferMode);
    DOREPLIFETIME(AWitchHutResearcher, ReplicatedTransferStartTime);
}

void AWitchHutResearcher::BeginPlay()
{
    Super::BeginPlay();
    WagonTransfer::RegisterWagonOrNpcCollisionIgnore(this, false);
    UpdateProximityPresentation(true);
    ApplyPropAndVisibility();
    UpdateRayTracingVisibility(true);
}

void AWitchHutResearcher::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ReleaseAppearanceAndAnims();
    if (ALumberMillTimberWagon* OldWagon = TickPrereqWagon.Get())
    {
        RemoveTickPrerequisiteActor(OldWagon);
    }
    TickPrereqWagon.Reset();
    Super::EndPlay(EndPlayReason);
}

void AWitchHutResearcher::EnsureVisualPreload()
{
    if (GetNetMode() == NM_DedicatedServer || VisualLoadHandle.IsValid()) return;
    TArray<FSoftObjectPath> Paths;
    Paths.Reserve(16);
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::BodySK));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::IdleAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::WalkAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::BrewCauldronAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::SortSpecimensAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::StudyScrollAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::CheckHerbRackAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::RideWagonAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::SitTavernAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::BoardWagonLAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::BoardWagonRAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::AlightWagonLAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::AlightWagonRAnim));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::HerbPropSM));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::FlaskPropSM));
    Paths.AddUnique(FSoftObjectPath(WitchHutResearcherAssets::ScrollPropSM));
    VisualLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            UpdateProximityPresentation(true);
        }));
}

void AWitchHutResearcher::ReleaseAppearanceAndAnims()
{
    if (VisualLoadHandle.IsValid())
    {
        VisualLoadHandle->CancelHandle();
        VisualLoadHandle.Reset();
    }
    if (BodyMesh)
    {
        BodyMesh->bPauseAnims = true;
        BodyMesh->SetAnimInstanceClass(nullptr);
        BodyMesh->SetSkeletalMeshAsset(nullptr);
        BodyMesh->SetComponentTickEnabled(false);
        BodyMesh->SetVisibility(false, true);
        BodyMesh->SetHiddenInGame(true, false);
        BodyMesh->SetVisibleInRayTracing(false);
        BodyMesh->MarkRenderStateDirty();
    }
    if (HandPropMesh)
    {
        if (BodyMesh && HandPropMesh->GetAttachSocketName() != NAME_None)
        {
            HandPropMesh->AttachToComponent(BodyMesh, FAttachmentTransformRules::KeepRelativeTransform, NAME_None);
        }
        HandPropMesh->SetStaticMesh(nullptr);
        HandPropMesh->SetVisibility(false);
    }
    bAppearanceApplied = false;
    bProximityRenderActive = false;
    bRTVisible = false;
}

void AWitchHutResearcher::SetLocalConversation(APlayerController* Viewer)
{
    LocalConversationViewer = Viewer;
    if (Viewer)
    {
        UpdateProximityPresentation(true);
    }
    ApplyPropAndVisibility();
}

void AWitchHutResearcher::SetServerPresentation(EResearcherAnimState InAnim, EResearcherProp InProp,
    float InSpeedCmPerSec, ALumberMillTimberWagon* InMountedWagon,
    EWagonTransferMode InTransferMode, float InTransferStartServerTime)
{
    if (!HasAuthority()) return;
    const uint8 NextAnim = static_cast<uint8>(InAnim);
    const uint8 NextProp = static_cast<uint8>(InProp);
    const uint8 NextTransfer = InMountedWagon ? static_cast<uint8>(InTransferMode) : 0;
    const float NextTransferStart = (InMountedWagon && NextTransfer != 0) ? InTransferStartServerTime : -1.f;
    const bool bMountChanged = (MountedWagon.Get() != InMountedWagon);
    const bool bMajor =
        (ReplicatedAnimState != NextAnim) ||
        (ReplicatedProp != NextProp) ||
        bMountChanged ||
        (ReplicatedTransferMode != NextTransfer);

    ReplicatedAnimState = NextAnim;
    ReplicatedProp = NextProp;
    ReplicatedMoveSpeed = InSpeedCmPerSec;
    MountedWagon = InMountedWagon;
    ReplicatedTransferMode = NextTransfer;
    if (!FMath::IsNearlyEqual(ReplicatedTransferStartTime, NextTransferStart, 0.01f))
    {
        ReplicatedTransferStartTime = NextTransferStart;
    }

    // Low net bandwidth when stationary/working/seated; crisp 10 Hz only while walking on foot!
    const float DesiredNetHz = (!InMountedWagon && InSpeedCmPerSec > 5.f) ? 10.f : 1.f;
    if (!FMath::IsNearlyEqual(GetNetUpdateFrequency(), DesiredNetHz, 0.1f))
    {
        SetNetUpdateFrequency(DesiredNetHz);
    }
    if (bMajor)
    {
        if (bMountChanged)
        {
            UpdateProximityPresentation(true);
        }
        ApplyPropAndVisibility();
        ForceNetUpdate();
    }
}

void AWitchHutResearcher::OnRep_ReplicatedMovement()
{
    if (HasAuthority())
    {
        Super::OnRep_ReplicatedMovement();
        return;
    }
    if (MountedWagon.IsValid())
    {
        bHasClientRepTarget = false;
        bWasMountedOnClient = true;
        return;
    }
    const FRepMovement& Rep = GetReplicatedMovement();
    ClientRepTargetLoc = Rep.Location;
    ClientRepTargetRot = Rep.Rotation;
    if (!bHasClientRepTarget || FVector::DistSquared(GetActorLocation(), ClientRepTargetLoc) > FMath::Square(450.0))
    {
        SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
        bHasClientRepTarget = true;
    }
    if (bProximityRenderActive || MountedWagon.IsValid())
    {
        SetActorTickInterval(0.f);
    }
}

void AWitchHutResearcher::OnRep_WorkState()
{
    UpdateProximityPresentation(true);
    ApplyPropAndVisibility();
    if (!HasAuthority())
    {
        const bool bNowMounted = MountedWagon.IsValid();
        if (bWasMountedOnClient && !bNowMounted)
        {
            // Immediate ground snap upon dismount eliminates any airborne client interpolation!
            const FRepMovement& Rep = GetReplicatedMovement();
            if (!Rep.Location.IsNearlyZero())
            {
                ClientRepTargetLoc = Rep.Location;
                ClientRepTargetRot = Rep.Rotation;
                SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
                bHasClientRepTarget = true;
            }
        }
        bWasMountedOnClient = bNowMounted;
    }
}

EResearcherAnimState AWitchHutResearcher::ResolveEffectiveAnimState() const
{
    const EResearcherAnimState BaseState = static_cast<EResearcherAnimState>(ReplicatedAnimState);
    // When conversing locally with a player on foot while standing/working, turn calmly to Idle instead of working sideways!
    if (LocalConversationViewer.IsValid() && !MountedWagon.IsValid() &&
        BaseState != EResearcherAnimState::Walk && BaseState != EResearcherAnimState::SitTavern &&
        BaseState != EResearcherAnimState::RideWagon &&
        BaseState != EResearcherAnimState::BoardWagonL && BaseState != EResearcherAnimState::BoardWagonR &&
        BaseState != EResearcherAnimState::AlightWagonL && BaseState != EResearcherAnimState::AlightWagonR)
    {
        return EResearcherAnimState::Idle;
    }
    return BaseState;
}

void AWitchHutResearcher::ApplyAppearanceAndAnims()
{
    if (bAppearanceApplied) return;
    if (GetNetMode() == NM_DedicatedServer)
    {
        bAppearanceApplied = true;
        return;
    }
    USkeletalMesh* BodySK = LoadObject<USkeletalMesh>(nullptr, WitchHutResearcherAssets::BodySK);
    if (!BodySK)
    {
        UE_LOG(LogTemp, Error, TEXT("WITCH_RESEARCHER missing BodySK: %s"), WitchHutResearcherAssets::BodySK);
        return;
    }
    BodyMesh->SetSkeletalMeshAsset(BodySK);

    // Unified SK_FemaleResearcher already includes the stitched Meshy 7.1 head and full Normandy outfit; hide legacy follower slots.
    for (USkeletalMeshComponent* LegacyPart : { HeadMesh.Get(), WorkwearMesh.Get() })
    {
        if (LegacyPart)
        {
            LegacyPart->SetSkeletalMeshAsset(nullptr);
            LegacyPart->SetVisibility(false, true);
            LegacyPart->SetHiddenInGame(true, true);
            LegacyPart->SetComponentTickEnabled(false);
        }
    }

    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UResearcherAnimInstance::StaticClass());
    if (auto* Anim = Cast<UResearcherAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->IdleClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::IdleAnim);
        Anim->WalkClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::WalkAnim);
        Anim->BrewCauldronClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::BrewCauldronAnim);
        Anim->SortSpecimensClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::SortSpecimensAnim);
        Anim->StudyScrollClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::StudyScrollAnim);
        Anim->CheckHerbRackClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::CheckHerbRackAnim);
        Anim->RideWagonClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::RideWagonAnim);
        Anim->SitTavernClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::SitTavernAnim);
        Anim->BoardWagonLClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::BoardWagonLAnim);
        Anim->BoardWagonRClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::BoardWagonRAnim);
        Anim->AlightWagonLClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::AlightWagonLAnim);
        Anim->AlightWagonRClip = LoadObject<UAnimSequence>(nullptr, WitchHutResearcherAssets::AlightWagonRAnim);
        Anim->SetAnimInputs(ResolveEffectiveAnimState(), ReplicatedMoveSpeed, ReplicatedWorkTempo, true, ActiveTransferElapsedSec);
    }
    if (HandPropMesh && BodyMesh && HandPropMesh->GetAttachSocketName() != TEXT("hand_r"))
    {
        HandPropMesh->AttachToComponent(BodyMesh, FAttachmentTransformRules::KeepRelativeTransform, TEXT("hand_r"));
    }
    bAppearanceApplied = true;
}

void AWitchHutResearcher::ApplyPropAndVisibility()
{
    if (!HandPropMesh || GetNetMode() == NM_DedicatedServer) return;
    if (!bAppearanceApplied || !bProximityRenderActive)
    {
        HandPropMesh->SetVisibility(false);
        return;
    }
    const EResearcherProp Prop = static_cast<EResearcherProp>(ReplicatedProp);
    const EResearcherAnimState EffState = ResolveEffectiveAnimState();
    if (Prop == EResearcherProp::None || MountedWagon.IsValid() ||
        EffState == EResearcherAnimState::Walk || EffState == EResearcherAnimState::SitTavern ||
        EffState == EResearcherAnimState::RideWagon || EffState == EResearcherAnimState::CheckHerbRack ||
        EffState == EResearcherAnimState::BoardWagonL || EffState == EResearcherAnimState::BoardWagonR ||
        EffState == EResearcherAnimState::AlightWagonL || EffState == EResearcherAnimState::AlightWagonR)
    {
        HandPropMesh->SetVisibility(false);
        return;
    }
    const TCHAR* MeshPath = (Prop == EResearcherProp::HerbBundle) ? WitchHutResearcherAssets::HerbPropSM
        : (Prop == EResearcherProp::AlchemyFlask ? WitchHutResearcherAssets::FlaskPropSM : WitchHutResearcherAssets::ScrollPropSM);
    if (UStaticMesh* SM = LoadObject<UStaticMesh>(nullptr, MeshPath))
    {
        if (HandPropMesh->GetStaticMesh() != SM)
        {
            HandPropMesh->SetStaticMesh(SM);
        }
        // Exact SK_FemaleResearcher hand_r local palm cavity (-X=fingers fwd, +Y=palm inward, +Z=thumb-up radial):
        if (Prop == EResearcherProp::HerbBundle)
        {
            HandPropMesh->SetRelativeLocationAndRotation(FVector(-8.2f, 3.8f, 9.5f), FRotator(0.f, 0.f, 0.f));
            HandPropMesh->SetRelativeScale3D(FVector(0.52f));
        }
        else if (Prop == EResearcherProp::AlchemyFlask)
        {
            HandPropMesh->SetRelativeLocationAndRotation(FVector(-8.2f, 3.6f, -5.5f), FRotator(0.f, 0.f, 0.f));
            HandPropMesh->SetRelativeScale3D(FVector(0.85f));
        }
        else
        {
            HandPropMesh->SetRelativeLocationAndRotation(FVector(-6.2f, 3.8f, 0.5f), FRotator(82.f, 0.f, 0.f));
            HandPropMesh->SetRelativeScale3D(FVector(0.78f));
        }
        HandPropMesh->SetVisibility(true);
    }
    else
    {
        HandPropMesh->SetVisibility(false);
    }
}

void AWitchHutResearcher::UpdateProximityPresentation(bool bForce)
{
    if (!BodyMesh) return;
    // Dedicated servers never render or evaluate skeletal poses for decorative NPC work loops.
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (!bProximityInitialized || bProximityRenderActive)
        {
            bProximityInitialized = true;
            bProximityRenderActive = false;
            BodyMesh->bPauseAnims = true;
            BodyMesh->SetComponentTickEnabled(false);
            BodyMesh->SetVisibility(false, true);
            BodyMesh->SetVisibleInRayTracing(false);
            if (HandPropMesh) HandPropMesh->SetVisibility(false);
        }
        const float DesiredDSTick = MountedWagon.IsValid() ? 0.f : 0.50f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DesiredDSTick, 0.01f))
        {
            SetActorTickInterval(DesiredDSTick);
        }
        return;
    }

    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (!bForce && bProximityInitialized && Now < NextProximityCheckAt) return;
    NextProximityCheckAt = Now + ((!bProximityRenderActive && !bAppearanceApplied && !MountedWagon.IsValid()) ? 0.50 : 0.20);

    bool bHasView = false;
    const double ViewDist = VillagePresentationView::Distance(*World, GetActorLocation(), 90.0, &bHasView);

    const float BaseEnterDist = CVarResearcherRenderDistCm.GetValueOnGameThread();
    bool bWantActive = (BaseEnterDist <= 0.f) || LocalConversationViewer.IsValid();
    if (!bWantActive)
    {
        const bool bMounted = MountedWagon.IsValid();
        const double EnterDist = bMounted
            ? FMath::Max(double(BaseEnterDist), double(WitchHutResearcherAssets::WagonMinRenderDistCm))
            : double(BaseEnterDist);
        const double Hysteresis = bMounted
            ? double(WitchHutResearcherAssets::WagonHysteresisCm)
            : double(WitchHutResearcherAssets::FootHysteresisCm);
        const double Cutoff = (bProximityInitialized && bProximityRenderActive) ? (EnterDist + Hysteresis) : EnterDist;
        bWantActive = bHasView && (ViewDist <= Cutoff);
    }

    const bool bForceKeepVisuals = bWantActive || LocalConversationViewer.IsValid();
    const FPSWorkerHeadAppearance::EOutpostVisualAction ResidencyAction = FPSWorkerHeadAppearance::EvaluateOutpostResidency(
        Now, ViewDist, bHasView, bAppearanceApplied, bForceKeepVisuals, /*bHiddenResting*/ false, LastVisualNeededAt);

    if (ResidencyAction == FPSWorkerHeadAppearance::EOutpostVisualAction::Release)
    {
        if (bAppearanceApplied || VisualLoadHandle.IsValid() || !bProximityInitialized || bProximityRenderActive)
        {
            ReleaseAppearanceAndAnims();
            bProximityInitialized = true;
        }
        const float DesiredIdleTick = MountedWagon.IsValid() ? 0.f : 0.50f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DesiredIdleTick, 0.01f))
        {
            SetActorTickInterval(DesiredIdleTick);
        }
        return;
    }
    if (ResidencyAction == FPSWorkerHeadAppearance::EOutpostVisualAction::PreloadOnly)
    {
        if (!bAppearanceApplied)
        {
            EnsureVisualPreload();
        }
    }
    else if (ResidencyAction == FPSWorkerHeadAppearance::EOutpostVisualAction::KeepOrHydrate && !bAppearanceApplied)
    {
        if (!bHasView || LocalConversationViewer.IsValid())
        {
            ApplyAppearanceAndAnims();
        }
        else
        {
            EnsureVisualPreload();
            if (!VisualLoadHandle.IsValid() || VisualLoadHandle->HasLoadCompleted())
            {
                ApplyAppearanceAndAnims();
            }
        }
    }

    if (bWantActive && !bAppearanceApplied)
    {
        // Still waiting for async visual bundle to finish before revealing BodyMesh (zero T-pose / invisible tick).
        bWantActive = false;
    }

    if (bProximityInitialized && bWantActive == bProximityRenderActive)
    {
        return;
    }

    bProximityInitialized = true;
    bProximityRenderActive = bWantActive;

    if (bWantActive)
    {
        SetActorTickInterval(0.f);
        BodyMesh->bPauseAnims = false;
        BodyMesh->SetComponentTickEnabled(true);
        BodyMesh->SetVisibility(true, false);
        BodyMesh->SetHiddenInGame(false, false);
        if (auto* Anim = Cast<UResearcherAnimInstance>(BodyMesh->GetAnimInstance()))
        {
            Anim->SetAnimInputs(ResolveEffectiveAnimState(), ReplicatedMoveSpeed, ReplicatedWorkTempo, true, ActiveTransferElapsedSec);
        }
        // Immediate 0-dt pose evaluation eliminates any first-frame T-pose or stale-pose pop on approach!
        BodyMesh->TickAnimation(0.f, false);
        BodyMesh->RefreshBoneTransforms();
        ApplyPropAndVisibility();
        UpdateRayTracingVisibility(true);
    }
    else
    {
        SetActorTickInterval(MountedWagon.IsValid() ? 0.f : 0.20f);
        BodyMesh->bPauseAnims = true;
        BodyMesh->SetComponentTickEnabled(false);
        BodyMesh->SetVisibility(false, true);
        BodyMesh->SetHiddenInGame(true, false);
        BodyMesh->SetVisibleInRayTracing(false);
        bRTVisible = false;
        if (HandPropMesh) HandPropMesh->SetVisibility(false);
    }
}

void AWitchHutResearcher::UpdateMountedSeatTransform()
{
    ALumberMillTimberWagon* Wagon = MountedWagon.Get();
    if (TickPrereqWagon.Get() != Wagon)
    {
        if (ALumberMillTimberWagon* Old = TickPrereqWagon.Get())
        {
            RemoveTickPrerequisiteActor(Old);
        }
        if (IsValid(Wagon))
        {
            AddTickPrerequisiteActor(Wagon);
        }
        TickPrereqWagon = Wagon;
    }
    if (!IsValid(Wagon))
    {
        ActiveTransferElapsedSec = -1.f;
        return;
    }

    if (USceneComponent* Anchor = Wagon->GetPassengerSeatAnchor())
    {
        const EWagonTransferMode Mode = static_cast<EWagonTransferMode>(ReplicatedTransferMode);
        if (WagonTransfer::IsTransferring(Mode))
        {
            UWorld* World = GetWorld();
            if (!CachedHills.IsValid() && World)
            {
                for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
                {
                    if (IsValid(*It)) { CachedHills = *It; break; }
                }
            }
            const double ServerNow = (World && World->GetGameState())
                ? World->GetGameState()->GetServerWorldTimeSeconds()
                : (World ? World->GetTimeSeconds() : 0.0);
            const float Elapsed = (ReplicatedTransferStartTime >= 0.f)
                ? FMath::Clamp(float(ServerNow - double(ReplicatedTransferStartTime)), 0.f, WagonTransfer::DurationFor(Mode))
                : 0.f;
            ActiveTransferElapsedSec = Elapsed;

            const FVector StageXY = WagonTransfer::ComputeGroundStagingXYWorld(Wagon, WagonTransfer::IsRightSide(Mode));
            const double GroundZ = CachedHills.IsValid() ? CachedHills->Height(StageXY.X, StageXY.Y) : Wagon->GetActorLocation().Z;
            FVector WorldPos;
            FRotator WorldRot;
            WagonTransfer::EvalWorldPose(Wagon, Anchor, Mode, Elapsed, GroundZ, WorldPos, WorldRot);
            SetActorLocationAndRotation(WorldPos, WorldRot);
            return;
        }

        ActiveTransferElapsedSec = -1.f;
        // Match ALumberMillWorker exact seated calibration on SM_LM_TimberWagon_Chassis (BodyMesh Z = 136 + 37 - 88 = 85 cm ->
        // A_FemaleResearcher_WagonSit buttocks flush on Z=136 oak bench, boots flush on Z=94 oak footboard, right hand on armrest rail!).
        const FTransform SeatTf = Anchor->GetComponentTransform();
        const FVector ActorLoc = SeatTf.TransformPosition(FVector(-6.0, 0.0, 37.0));
        const FRotator ActorRot = SeatTf.GetRotation().Rotator();
        SetActorLocationAndRotation(ActorLoc, ActorRot);
    }
}

void AWitchHutResearcher::UpdateRayTracingVisibility(bool bForce)
{
    if (GetNetMode() == NM_DedicatedServer || !bProximityRenderActive) return;
    // Match VillageTavernKeeper & VillageTavernBard: keep 153k-tri unified MetaHuman mesh out of HWRT BLAS
    // so Tavern evening convergence avoids per-frame dynamic BLAS refits (BodyMesh still casts VSM shadows).
    if (bForce || bRTVisible)
    {
        bRTVisible = false;
        if (BodyMesh) BodyMesh->SetVisibleInRayTracing(false);
    }
}

void AWitchHutResearcher::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    UpdateMountedSeatTransform();
    if (!MountedWagon.IsValid() && !HasAuthority() && bHasClientRepTarget)
    {
        const FVector NewLoc = FMath::VInterpTo(GetActorLocation(), ClientRepTargetLoc, DeltaSeconds, 12.f);
        const FRotator NewRot = FMath::RInterpTo(GetActorRotation(), ClientRepTargetRot, DeltaSeconds, 12.f);
        SetActorLocationAndRotation(NewLoc, NewRot);
    }

    UpdateProximityPresentation(false);
    if (!bProximityRenderActive)
    {
        return;
    }
    UpdateRayTracingVisibility(false);

    // Gentle local facing toward conversing player when standing on foot (at Idle or any workstation!).
    const EResearcherAnimState BaseState = static_cast<EResearcherAnimState>(ReplicatedAnimState);
    if (!MountedWagon.IsValid() && BaseState != EResearcherAnimState::Walk &&
        BaseState != EResearcherAnimState::SitTavern && BaseState != EResearcherAnimState::RideWagon)
    {
        if (APlayerController* Viewer = LocalConversationViewer.Get())
        {
            if (const APawn* P = Viewer->GetPawn())
            {
                const FVector Delta = (P->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
                if (!Delta.IsNearlyZero())
                {
                    const FRotator Goal(0.f, FMath::RadiansToDegrees(FMath::Atan2(Delta.Y, Delta.X)), 0.f);
                    SetActorRotation(FMath::RInterpTo(GetActorRotation(), Goal, DeltaSeconds, 7.f));
                }
            }
        }
    }

    if (auto* Anim = Cast<UResearcherAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->SetAnimInputs(ResolveEffectiveAnimState(), ReplicatedMoveSpeed, ReplicatedWorkTempo, false, ActiveTransferElapsedSec);
    }
}
