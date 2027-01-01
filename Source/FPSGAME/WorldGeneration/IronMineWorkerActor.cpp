#include "IronMineWorkerActor.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "WagonTransferMotion.h"
#include "FPSWorkerHeadAppearance.h"
#include "IronMineOreWagon.h"
#include "TemperateHillsWorld.h"
#include "VillagePresentationView.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Particles/ParticleSystem.h"
#include "Sound/SoundBase.h"

namespace IronMineWorkerAssets
{
    const TCHAR* BodySK = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body.SK_Smith_Body");
    const TCHAR* CoveredMat = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials/M_Smith_Covered.M_Smith_Covered");

    // Distinct outfit permutation vs LumberMill & Quarry, sharing SKM_Jason_body_Skeleton.
    const TCHAR* RoleWorkwear[3] = {
        TEXT("/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Workwear.SK_MasterArtisan_Workwear"),
        TEXT("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Outfit.SK_Smith_Outfit"),
        TEXT("/Game/Characters/VillageCarpenterNPC/Outfit/SK_Carpenter_Workwear.SK_Carpenter_Workwear"),
    };

    const TCHAR* IdleAnim = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath.A_Smith_StandingBreath");
    const TCHAR* WalkAnim = TEXT("/Game/Characters/JasonPlayer20261003/Animations/J_MF_Unarmed_Walk_Fwd.J_MF_Unarmed_Walk_Fwd");
    const TCHAR* PickaxeMineAnim = TEXT("/Game/ForestPathStudy/VillageRegion/IronMine/Animations/A_IM_PickaxeMine_Loop.A_IM_PickaxeMine_Loop");
    const TCHAR* ChiselStoneAnim = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_ChiselStone_Loop.A_QRY_ChiselStone_Loop");
    const TCHAR* CarryOreAnim = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_CarryStone_Walk.A_QRY_CarryStone_Walk");
    const TCHAR* DriveWagonAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_DriveWagon_Idle.A_LJ_DriveWagon_Idle");
    const TCHAR* SitTavernAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_SitTavern_Relaxed.A_LJ_SitTavern_Relaxed");
    const TCHAR* BoardWagonLAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_BoardWagon_L.A_LJ_BoardWagon_L");
    const TCHAR* BoardWagonRAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_BoardWagon_R.A_LJ_BoardWagon_R");
    const TCHAR* AlightWagonLAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_AlightWagon_L.A_LJ_AlightWagon_L");
    const TCHAR* AlightWagonRAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_AlightWagon_R.A_LJ_AlightWagon_R");

    const TCHAR* PickaxeSM = TEXT("/Game/Items/ProductionTools/RusticPickaxe20260919/SM_RusticPickaxe.SM_RusticPickaxe");
    const TCHAR* HammerSM = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonHammer.SM_QRY_MasonHammer");
    const TCHAR* ChiselSM = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonChisel.SM_QRY_MasonChisel");
    const TCHAR* CarriedOreSM = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_CarriedStoneBlock.SM_QRY_CarriedStoneBlock");
    const TCHAR* IronOreMat = TEXT("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_OreHeap_CrushedIron.MI_IM_OreHeap_CrushedIron");
    const TCHAR* OreChipVfx = TEXT("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Destruction/P_Destruction_Concrete.P_Destruction_Concrete");
    const TCHAR* PickaxeHitSfx = TEXT("/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Mining/SC_Pickaxe_Hit.SC_Pickaxe_Hit");

    constexpr float MaxDrawDistCm = 16000.f;

    inline float RoleBaseActionRate(uint8 Role)
    {
        if (Role == 0) return 0.94f; // Heavy rhythmic iron-seam pickaxe strikes
        if (Role == 1) return 1.06f; // Brisk slag-chipping & ingot dressing
        return 1.00f;
    }
}

AIronMineWorker::AIronMineWorker()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PrePhysics;
    bReplicates = true;
    bAlwaysRelevant = false;
    SetNetCullDistanceSquared(FMath::Square(18000.f)); // 180 m net cull (> 155 m visual residency release)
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
    // Workwear boot soles extend to Z=-2.69 cm below skeleton origin -> -85.2 cm seats soles 0.0 cm flush on ground.
    BodyMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -85.2f), FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetReceivesDecals(false);
    BodyMesh->bComponentUseFixedSkelBounds = true;
    BodyMesh->SetBoundsScale(1.65f);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    BodyMesh->bEnableUpdateRateOptimizations = false;
    BodyMesh->PrimaryComponentTick.TickGroup = TG_PrePhysics;
    BodyMesh->LDMaxDrawDistance = IronMineWorkerAssets::MaxDrawDistCm;

    auto MakeFollower = [&](const TCHAR* Name)
    {
        auto* Comp = CreateDefaultSubobject<USkeletalMeshComponent>(Name);
        Comp->SetupAttachment(BodyMesh);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetReceivesDecals(false);
        Comp->bUseAttachParentBound = true;
        Comp->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        Comp->bEnableUpdateRateOptimizations = false;
        Comp->PrimaryComponentTick.TickGroup = TG_PrePhysics;
        Comp->LDMaxDrawDistance = IronMineWorkerAssets::MaxDrawDistCm;
        return Comp;
    };

    HeadMesh = MakeFollower(TEXT("HeadMesh"));
    WorkwearMesh = MakeFollower(TEXT("WorkwearMesh"));

    auto MakeTool = [&](const TCHAR* Name)
    {
        auto* Comp = CreateDefaultSubobject<UStaticMeshComponent>(Name);
        Comp->SetupAttachment(BodyMesh);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetReceivesDecals(false);
        Comp->LDMaxDrawDistance = IronMineWorkerAssets::MaxDrawDistCm;
        Comp->SetVisibility(false);
        return Comp;
    };

    ToolMesh = MakeTool(TEXT("ToolMesh"));
    OffhandToolMesh = MakeTool(TEXT("OffhandToolMesh"));
}

void AIronMineWorker::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AIronMineWorker, WorkerRole);
    DOREPLIFETIME(AIronMineWorker, ReplicatedAnimState);
    DOREPLIFETIME(AIronMineWorker, ReplicatedTool);
    DOREPLIFETIME(AIronMineWorker, ReplicatedMoveSpeed);
    DOREPLIFETIME(AIronMineWorker, ReplicatedWorkTempo);
    DOREPLIFETIME(AIronMineWorker, bRestingIndoors);
    DOREPLIFETIME(AIronMineWorker, ImpactPoint);
    DOREPLIFETIME(AIronMineWorker, MountedWagon);
    DOREPLIFETIME(AIronMineWorker, ReplicatedTransferMode);
    DOREPLIFETIME(AIronMineWorker, ReplicatedTransferStartTime);
}

void AIronMineWorker::BeginPlay()
{
    Super::BeginPlay();
    WagonTransfer::RegisterWagonOrNpcCollisionIgnore(this, false);
    if (BodyMesh)
    {
        BodyMesh->AddTickPrerequisiteActor(this);
        if (HeadMesh)
        {
            HeadMesh->AddTickPrerequisiteActor(this);
            HeadMesh->AddTickPrerequisiteComponent(BodyMesh);
        }
    }
    if (GetNetMode() == NM_DedicatedServer)
    {
        ApplyAppearanceAndAnims();
        ApplyToolAndVisibility();
        SetActorTickInterval(MountedWagon.IsValid() ? 0.f : 0.25f);
        return;
    }
    ApplyToolAndVisibility();
    UpdateRayTracingVisibility(true);
}

void AIronMineWorker::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (AIronMineOreWagon* OldWagon = TickPrereqWagon.Get())
    {
        RemoveTickPrerequisiteActor(OldWagon);
    }
    TickPrereqWagon.Reset();
    ReleaseAppearanceAndAnims();
    Super::EndPlay(EndPlayReason);
}

void AIronMineWorker::InitializeRole(EIronMineWorkerRole InRole)
{
    if (!HasAuthority()) return;
    WorkerRole = static_cast<uint8>(InRole);
    ActionRateScale = IronMineWorkerAssets::RoleBaseActionRate(WorkerRole);
    if (GetNetMode() != NM_DedicatedServer)
    {
        if (bAppearanceApplied && AppliedRole != WorkerRole)
        {
            ReleaseAppearanceAndAnims();
        }
        UpdateRayTracingVisibility(true);
    }
    ApplyToolAndVisibility();
    ForceNetUpdate();
}

void AIronMineWorker::SetServerPresentation(EQuarryWorkerAnimState InAnim, EIronMineWorkerTool InTool,
    float InSpeedCmPerSec, bool bInRestingIndoors, const FVector& InImpactPoint, AIronMineOreWagon* InMountedWagon,
    EWagonTransferMode InTransferMode, float InTransferStartServerTime)
{
    if (!HasAuthority()) return;
    const uint8 NextAnim = static_cast<uint8>(InAnim);
    const uint8 NextTool = static_cast<uint8>(InTool);
    const uint8 NextTransfer = InMountedWagon ? static_cast<uint8>(InTransferMode) : 0;
    const float NextTransferStart = (InMountedWagon && NextTransfer != 0) ? InTransferStartServerTime : -1.f;
    const bool bMajorChange =
        (ReplicatedAnimState != NextAnim) ||
        (ReplicatedTool != NextTool) ||
        (bRestingIndoors != bInRestingIndoors) ||
        (MountedWagon.Get() != InMountedWagon) ||
        (ReplicatedTransferMode != NextTransfer);

    ReplicatedAnimState = NextAnim;
    ReplicatedTool = NextTool;
    if (!FMath::IsNearlyEqual(ReplicatedMoveSpeed, InSpeedCmPerSec, 1.f))
    {
        ReplicatedMoveSpeed = InSpeedCmPerSec;
    }
    bRestingIndoors = bInRestingIndoors;
    if (FVector::DistSquared(FVector(ImpactPoint), InImpactPoint) > 4.0)
    {
        ImpactPoint = InImpactPoint;
    }
    MountedWagon = InMountedWagon;
    ReplicatedTransferMode = NextTransfer;
    if (!FMath::IsNearlyEqual(ReplicatedTransferStartTime, NextTransferStart, 0.01f))
    {
        ReplicatedTransferStartTime = NextTransferStart;
    }

    const float DesiredNetHz = (!bInRestingIndoors && !InMountedWagon && InSpeedCmPerSec > 5.f) ? 10.f : 1.f;
    if (!FMath::IsNearlyEqual(GetNetUpdateFrequency(), DesiredNetHz, 0.1f))
    {
        SetNetUpdateFrequency(DesiredNetHz);
    }

    if (bMajorChange)
    {
        ApplyToolAndVisibility();
        ForceNetUpdate();
    }
}

void AIronMineWorker::OnRep_ReplicatedMovement()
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
    if (!bHasClientRepTarget || bRestingIndoors || FVector::DistSquared(GetActorLocation(), ClientRepTargetLoc) > FMath::Square(450.0))
    {
        SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
        FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
        bHasClientRepTarget = true;
    }
}

void AIronMineWorker::OnRep_WorkerRole()
{
    ActionRateScale = IronMineWorkerAssets::RoleBaseActionRate(WorkerRole);
    if (bAppearanceApplied && AppliedRole != WorkerRole)
    {
        ReleaseAppearanceAndAnims();
    }
    UpdateRayTracingVisibility(true);
    ApplyToolAndVisibility();
}

void AIronMineWorker::OnRep_WorkState()
{
    ApplyToolAndVisibility();
    if (!HasAuthority())
    {
        const bool bNowMounted = MountedWagon.IsValid();
        if (bWasMountedOnClient && !bNowMounted)
        {
            const FRepMovement& Rep = GetReplicatedMovement();
            if (!Rep.Location.IsNearlyZero())
            {
                ClientRepTargetLoc = Rep.Location;
                ClientRepTargetRot = Rep.Rotation;
                SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
                FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(HeadMesh, HeadGrooms);
                bHasClientRepTarget = true;
            }
        }
        bWasMountedOnClient = bNowMounted;
    }
}

void AIronMineWorker::EnsureVisualPreload()
{
    if (GetNetMode() == NM_DedicatedServer) return;
    const uint8 ClampedRole = FMath::Clamp<uint8>(WorkerRole, 0, 2);
    if (VisualLoadHandle.IsValid() && PreloadedRole == ClampedRole && !VisualLoadHandle->WasCanceled()) return;
    if (VisualLoadHandle) VisualLoadHandle->CancelHandle();
    VisualLoadHandle.Reset();
    PreloadedRole = ClampedRole;

    TArray<FSoftObjectPath> Paths;
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::BodySK));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::CoveredMat));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::RoleWorkwear[ClampedRole]));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::IdleAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::WalkAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::PickaxeMineAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::ChiselStoneAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::CarryOreAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::DriveWagonAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::SitTavernAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::BoardWagonLAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::BoardWagonRAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::AlightWagonLAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::AlightWagonRAnim));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::PickaxeSM));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::HammerSM));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::ChiselSM));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::CarriedOreSM));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::IronOreMat));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::OreChipVfx));
    Paths.AddUnique(FSoftObjectPath(IronMineWorkerAssets::PickaxeHitSfx));
    FPSWorkerHeadAppearance::GatherWorkerRoleHeadAssetPaths(
        FPSWorkerHeadAppearance::EWorkerSite::IronMine, ClampedRole, Paths);

    VisualLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        MoveTemp(Paths),
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            if (IsValid(this) && GetWorld() && !GetWorld()->bIsTearingDown)
            {
                UpdateRayTracingVisibility(true);
            }
        }));
}

void AIronMineWorker::ReleaseAppearanceAndAnims()
{
    if (VisualLoadHandle)
    {
        VisualLoadHandle->CancelHandle();
        VisualLoadHandle.Reset();
    }
    PreloadedRole = 255;
    if (!bAppearanceApplied && HeadGrooms.IsEmpty()) return;

    if (BodyMesh && BodyPoseFinalizedHandle.IsValid())
    {
        BodyMesh->UnregisterOnBoneTransformsFinalizedDelegate(BodyPoseFinalizedHandle);
        BodyPoseFinalizedHandle.Reset();
    }
    FPSWorkerHeadAppearance::ReleaseWorkerHead(HeadMesh, HeadGrooms);
    if (BodyMesh)
    {
        BodyMesh->SetVisibility(false, true);
        BodyMesh->SetVisibleInRayTracing(false);
        BodyMesh->SetComponentTickEnabled(false);
        BodyMesh->SetAnimInstanceClass(nullptr);
        BodyMesh->SetSkeletalMeshAsset(nullptr);
        BodyMesh->EmptyOverrideMaterials();
    }
    if (WorkwearMesh)
    {
        WorkwearMesh->SetVisibility(false, true);
        WorkwearMesh->SetVisibleInRayTracing(false);
        WorkwearMesh->SetComponentTickEnabled(false);
        WorkwearMesh->SetLeaderPoseComponent(nullptr);
        WorkwearMesh->SetSkeletalMeshAsset(nullptr);
    }
    for (UStaticMeshComponent* T : { ToolMesh.Get(), OffhandToolMesh.Get() })
    {
        if (T)
        {
            T->SetVisibility(false);
            T->SetStaticMesh(nullptr);
            T->EmptyOverrideMaterials();
        }
    }
    PickaxeMeshAsset = nullptr;
    HammerMeshAsset = nullptr;
    ChiselMeshAsset = nullptr;
    CarriedOreMeshAsset = nullptr;
    IronOreMatAsset = nullptr;
    OreChipVfx = nullptr;
    PickaxeHitSfx = nullptr;
    bWorkerRTVisible = false;
    bAppearanceApplied = false;
    AppliedRole = 255;
}

void AIronMineWorker::ApplyAppearanceAndAnims()
{
    const uint8 ClampedRole = FMath::Clamp<uint8>(WorkerRole, 0, 2);
    if (bAppearanceApplied && AppliedRole == ClampedRole) return;

    if (GetNetMode() == NM_DedicatedServer)
    {
        BodyMesh->SetSkeletalMeshAsset(nullptr);
        BodyMesh->SetVisibility(false);
        BodyMesh->SetComponentTickEnabled(false);
        HeadMesh->SetSkeletalMeshAsset(nullptr);
        HeadMesh->SetVisibility(false);
        HeadMesh->SetComponentTickEnabled(false);
        WorkwearMesh->SetSkeletalMeshAsset(nullptr);
        WorkwearMesh->SetVisibility(false);
        WorkwearMesh->SetComponentTickEnabled(false);
        bAppearanceApplied = true;
        AppliedRole = ClampedRole;
        return;
    }

    USkeletalMesh* BodySK = LoadObject<USkeletalMesh>(nullptr, IronMineWorkerAssets::BodySK);
    USkeletalMesh* WearSK = LoadObject<USkeletalMesh>(nullptr, IronMineWorkerAssets::RoleWorkwear[ClampedRole]);
    if (!BodySK)
    {
        UE_LOG(LogTemp, Error, TEXT("IRONMINE_WORKER role=%u missing BodySK"), ClampedRole);
        return;
    }

    BodyMesh->SetSkeletalMeshAsset(BodySK);
    BodyMesh->SetComponentTickEnabled(true);
    BodyMesh->AddTickPrerequisiteActor(this);
    if (!BodyPoseFinalizedHandle.IsValid())
    {
        BodyPoseFinalizedHandle = BodyMesh->RegisterOnBoneTransformsFinalizedDelegate(
            FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &AIronMineWorker::OnBodyPoseFinalized));
    }
    if (UMaterialInterface* Covered = LoadObject<UMaterialInterface>(nullptr, IronMineWorkerAssets::CoveredMat))
    {
        BodyMesh->SetMaterial(0, Covered);
        BodyMesh->SetMaterial(3, Covered);
        BodyMesh->SetMaterial(5, Covered);
    }
    if (WearSK)
    {
        WorkwearMesh->SetSkeletalMeshAsset(WearSK);
        WorkwearMesh->SetLeaderPoseComponent(BodyMesh);
        WorkwearMesh->SetComponentTickEnabled(false);
    }

    // Initialize BodyMesh AnimInstance BEFORE ApplyWorkerHead so CopyPoseFromMesh + HairStrands Grooms bind to live body pose immediately.
    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UQuarryWorkerAnimInstance::StaticClass());
    if (auto* Anim = Cast<UQuarryWorkerAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->IdleClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::IdleAnim);
        Anim->WalkClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::WalkAnim);
        Anim->PickaxeMineClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::PickaxeMineAnim);
        Anim->ChiselStoneClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::ChiselStoneAnim);
        Anim->CarryStoneWalkClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::CarryOreAnim);
        Anim->DriveWagonClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::DriveWagonAnim);
        Anim->SitTavernClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::SitTavernAnim);
        Anim->BoardWagonLClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::BoardWagonLAnim);
        Anim->BoardWagonRClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::BoardWagonRAnim);
        Anim->AlightWagonLClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::AlightWagonLAnim);
        Anim->AlightWagonRClip = LoadObject<UAnimSequence>(nullptr, IronMineWorkerAssets::AlightWagonRAnim);
    }
    if (BodyMesh->IsRegistered() && !BodyMesh->IsRunningParallelEvaluation())
    {
        BodyMesh->RefreshBoneTransforms();
    }
    FPSWorkerHeadAppearance::ApplyWorkerHead(
        this, BodyMesh, HeadMesh, HeadGrooms,
        FPSWorkerHeadAppearance::EWorkerSite::IronMine, ClampedRole, IronMineWorkerAssets::MaxDrawDistCm);

    PickaxeMeshAsset = LoadObject<UStaticMesh>(nullptr, IronMineWorkerAssets::PickaxeSM);
    HammerMeshAsset = LoadObject<UStaticMesh>(nullptr, IronMineWorkerAssets::HammerSM);
    ChiselMeshAsset = LoadObject<UStaticMesh>(nullptr, IronMineWorkerAssets::ChiselSM);
    CarriedOreMeshAsset = LoadObject<UStaticMesh>(nullptr, IronMineWorkerAssets::CarriedOreSM);
    IronOreMatAsset = LoadObject<UMaterialInterface>(nullptr, IronMineWorkerAssets::IronOreMat);
    OreChipVfx = LoadObject<UParticleSystem>(nullptr, IronMineWorkerAssets::OreChipVfx);
    PickaxeHitSfx = LoadObject<USoundBase>(nullptr, IronMineWorkerAssets::PickaxeHitSfx);

    bAppearanceApplied = true;
    AppliedRole = ClampedRole;
}

void AIronMineWorker::ApplyToolAndVisibility()
{
    const bool bVisible = !bRestingIndoors;
    SetActorHiddenInGame(!bVisible);
    Capsule->SetCollisionEnabled(bVisible ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
    if (GetNetMode() == NM_DedicatedServer || !bAppearanceApplied) return;

    BodyMesh->SetVisibility(bVisible);
    FPSWorkerHeadAppearance::SetWorkerHeadVisibility(HeadMesh, HeadGrooms, bVisible, bWorkerRTVisible);
    WorkwearMesh->SetVisibility(bVisible);

    const EIronMineWorkerTool Tool = static_cast<EIronMineWorkerTool>(ReplicatedTool);
    UStaticMesh* Primary = nullptr;
    UStaticMesh* Offhand = nullptr;
    bool bUseIronOreOverride = false;
    if (bVisible)
    {
        if (Tool == EIronMineWorkerTool::Pickaxe)
        {
            Primary = PickaxeMeshAsset;
        }
        else if (Tool == EIronMineWorkerTool::HammerAndChisel)
        {
            Primary = HammerMeshAsset;
            Offhand = ChiselMeshAsset;
        }
        else if (Tool == EIronMineWorkerTool::CarriedIronOre)
        {
            Primary = CarriedOreMeshAsset;
            bUseIronOreOverride = true;
        }
    }

    if (Primary)
    {
        if (ToolMesh->GetStaticMesh() != Primary) ToolMesh->SetStaticMesh(Primary);
        if (bUseIronOreOverride && IronOreMatAsset)
        {
            for (int32 S = 0; S < ToolMesh->GetNumMaterials(); ++S)
            {
                ToolMesh->SetMaterial(S, IronOreMatAsset);
            }
        }
        else
        {
            ToolMesh->EmptyOverrideMaterials();
        }
        ToolMesh->SetVisibility(true);
    }
    else
    {
        ToolMesh->SetVisibility(false);
    }

    if (Offhand)
    {
        if (OffhandToolMesh->GetStaticMesh() != Offhand) OffhandToolMesh->SetStaticMesh(Offhand);
        OffhandToolMesh->SetVisibility(true);
    }
    else
    {
        OffhandToolMesh->SetVisibility(false);
    }
}

void AIronMineWorker::UpdateRayTracingVisibility(bool bForce)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (!bForce && Now < NextWorkerRTCheckAt) return;
    NextWorkerRTCheckAt = Now + 0.5;

    bool bHasView = false;
    const double Dist = VillagePresentationView::Distance(*World, GetActorLocation(), 0., &bHasView);
    const uint8 ClampedRole = FMath::Clamp<uint8>(WorkerRole, 0, 2);
    const auto Action = FPSWorkerHeadAppearance::EvaluateOutpostResidency(
        Now, Dist, bHasView, bAppearanceApplied, /*bForceKeep=*/false, bRestingIndoors, LastVisualNeededAt);

    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::Release)
    {
        ReleaseAppearanceAndAnims();
        const float DormantTick = MountedWagon.IsValid() ? 0.f : 0.50f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DormantTick, 0.01f)) SetActorTickInterval(DormantTick);
        return;
    }
    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::PreloadOnly)
    {
        EnsureVisualPreload();
        const float WarmTick = MountedWagon.IsValid() ? 0.f : 0.35f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), WarmTick, 0.01f)) SetActorTickInterval(WarmTick);
        return;
    }
    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::KeepOrHydrate
        && (!bAppearanceApplied || AppliedRole != ClampedRole))
    {
        if (!bHasView)
        {
            ApplyAppearanceAndAnims();
            ApplyToolAndVisibility();
        }
        else
        {
            EnsureVisualPreload();
            if (VisualLoadHandle.IsValid() && VisualLoadHandle->HasLoadCompleted())
            {
                ApplyAppearanceAndAnims();
                ApplyToolAndVisibility();
            }
        }
    }
    if (!bAppearanceApplied)
    {
        const float WaitTick = MountedWagon.IsValid() ? 0.f : 0.25f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), WaitTick, 0.01f)) SetActorTickInterval(WaitTick);
        return;
    }
    if (!FMath::IsNearlyZero(GetActorTickInterval())) SetActorTickInterval(0.f);

    const double PhysDist = bHasView ? VillagePresentationView::BudgetDistance(*World, GetActorLocation(), 0.) : Dist;
    static const auto* RTDistCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.ResidentRayTracingDistCm"));
    const float LimitCm = FMath::Min(RTDistCVar ? RTDistCVar->GetFloat() : 1800.f, 800.f);
    bool bWantRT = !bRestingIndoors;
    if (bWantRT && LimitCm > 0.f)
    {
        const double Cutoff = bWorkerRTVisible ? (double(LimitCm) + 200.) : double(LimitCm);
        bWantRT = bHasView && PhysDist <= Cutoff;
    }
    FPSWorkerHeadAppearance::UpdateWorkerHeadDetail(HeadMesh, HeadGrooms, static_cast<float>(PhysDist), bHasView && !bRestingIndoors, !bRestingIndoors);
    // Keep URO disabled while LOD0 Head/Grooms are active; OnlyTickPoseWhenRendered skips occluded/off-screen workers.
    const bool bNearDetail = (HeadMesh && HeadMesh->GetForcedLOD() == 1);
    const bool bWantBodyURO = !bNearDetail && !bWantRT && !MountedWagon.IsValid();
    const auto DesiredAnimTick = (MountedWagon.IsValid() && !bRestingIndoors)
        ? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
        : EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    for (USkeletalMeshComponent* Comp : { BodyMesh.Get(), WorkwearMesh.Get() })
    {
        if (Comp && Comp->bEnableUpdateRateOptimizations != bWantBodyURO)
        {
            Comp->bEnableUpdateRateOptimizations = bWantBodyURO;
        }
    }
    if (BodyMesh && BodyMesh->VisibilityBasedAnimTickOption != DesiredAnimTick)
    {
        BodyMesh->VisibilityBasedAnimTickOption = DesiredAnimTick;
    }
    if (HeadMesh)
    {
        if (HeadMesh->bEnableUpdateRateOptimizations) HeadMesh->bEnableUpdateRateOptimizations = false;
        if (HeadMesh->VisibilityBasedAnimTickOption != DesiredAnimTick) HeadMesh->VisibilityBasedAnimTickOption = DesiredAnimTick;
    }
    if (bForce || bWantRT != bWorkerRTVisible)
    {
        bWorkerRTVisible = bWantRT;
        for (USkeletalMeshComponent* Comp : { BodyMesh.Get(), WorkwearMesh.Get() })
            if (Comp) Comp->SetVisibleInRayTracing(bWantRT);
        FPSWorkerHeadAppearance::SetWorkerHeadRayTracing(HeadMesh, HeadGrooms, bWantRT);
    }
}

void AIronMineWorker::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (GetNetMode() == NM_DedicatedServer)
    {
        const float DSTick = MountedWagon.IsValid() ? 0.f : 0.25f;
        if (!FMath::IsNearlyEqual(GetActorTickInterval(), DSTick, 0.01f)) SetActorTickInterval(DSTick);
        if (!bRestingIndoors) UpdateMountedSeatTransform();
        return;
    }

    UpdateRayTracingVisibility(false);

    if (bRestingIndoors) return;

    UpdateMountedSeatTransform();

    if (!HasAuthority() && !MountedWagon.IsValid() && bHasClientRepTarget)
    {
        if (!bAppearanceApplied)
        {
            SetActorLocationAndRotation(ClientRepTargetLoc, ClientRepTargetRot);
        }
        else
        {
            const float InterpDt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
            const FVector SmoothLoc = FMath::VInterpTo(GetActorLocation(), ClientRepTargetLoc, InterpDt, 10.f);
            const FRotator SmoothRot = FMath::RInterpTo(GetActorRotation(), ClientRepTargetRot, InterpDt, 12.f);
            SetActorLocationAndRotation(SmoothLoc, SmoothRot);
        }
    }

    if (!bAppearanceApplied) return;

    if (auto* Anim = Cast<UQuarryWorkerAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        const float EffectiveRate = ActionRateScale * FMath::Clamp(ReplicatedWorkTempo, 0.85f, 1.35f);
        Anim->SetAnimInputs(static_cast<EQuarryWorkerAnimState>(ReplicatedAnimState), ReplicatedMoveSpeed, EffectiveRate, ActiveTransferElapsedSec);
    }

    TickWorkImpactFeedback();
}

void AIronMineWorker::OnBodyPoseFinalized()
{
    if (GetNetMode() == NM_DedicatedServer || bRestingIndoors || !bAppearanceApplied) return;
    if (BodyMesh && BodyMesh->WasRecentlyRendered(0.35f))
    {
        UpdateDynamicToolTransform();
        if (AIronMineOreWagon* Wagon = MountedWagon.Get())
        {
            Wagon->RefreshDynamicReins();
        }
    }
}

void AIronMineWorker::UpdateMountedSeatTransform()
{
    AIronMineOreWagon* Wagon = MountedWagon.Get();
    if (TickPrereqWagon.Get() != Wagon)
    {
        if (AIronMineOreWagon* OldWagon = TickPrereqWagon.Get())
        {
            RemoveTickPrerequisiteActor(OldWagon);
        }
        if (IsValid(Wagon))
        {
            AddTickPrerequisiteActor(Wagon);
        }
        TickPrereqWagon = Wagon;
    }
    if (!IsValid(Wagon) || !Wagon->GetDriverSeatAnchor())
    {
        ActiveTransferElapsedSec = -1.f;
        return;
    }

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
        WagonTransfer::EvalWorldPose(Wagon, Wagon->GetDriverSeatAnchor(), Mode, Elapsed, GroundZ, WorldPos, WorldRot, 34.2);
        SetActorLocationAndRotation(WorldPos, WorldRot);
        return;
    }

    ActiveTransferElapsedSec = -1.f;
    const FTransform SeatTf = Wagon->GetDriverSeatAnchor()->GetComponentTransform();
    const FVector WorldPos = SeatTf.TransformPosition(FVector(-6.0, 0.0, 34.2));
    SetActorLocationAndRotation(WorldPos, SeatTf.Rotator());
    if (GetNetMode() != NM_DedicatedServer && BodyMesh && BodyMesh->WasRecentlyRendered(0.35f))
    {
        Wagon->RefreshDynamicReins();
    }
}

void AIronMineWorker::UpdateDynamicToolTransform()
{
    if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) return;

    const EIronMineWorkerTool Tool = static_cast<EIronMineWorkerTool>(ReplicatedTool);
    if (Tool == EIronMineWorkerTool::Pickaxe && ToolMesh && ToolMesh->IsVisible())
    {
        const FTransform HandRWorld = BodyMesh->GetSocketTransform(TEXT("hand_r"), RTS_World);
        static const FTransform PickaxeInHandR(
            FQuat(-0.338, 0.118653, 0.877201, -0.319682).GetNormalized(),
            FVector(-9.1242, 2.5224, 1.0574),
            FVector(1.0));
        ToolMesh->SetWorldTransform(PickaxeInHandR * HandRWorld);
    }
    else if (Tool == EIronMineWorkerTool::HammerAndChisel)
    {
        if (ToolMesh && ToolMesh->IsVisible())
        {
            const FTransform HandRWorld = BodyMesh->GetSocketTransform(TEXT("hand_r"), RTS_World);
            static const FTransform HammerInHandR(
                FQuat(-0.612194, 0.101275, 0.777669, -0.100956).GetNormalized(),
                FVector(-6.456, 3.1618, 0.0763),
                FVector(1.0));
            ToolMesh->SetWorldTransform(HammerInHandR * HandRWorld);
        }
        if (OffhandToolMesh && OffhandToolMesh->IsVisible())
        {
            const FTransform HandLWorld = BodyMesh->GetSocketTransform(TEXT("hand_l"), RTS_World);
            static const FTransform ChiselInHandL(
                FQuat(-0.942685, -0.239617, -0.228104, -0.043553).GetNormalized(),
                FVector(6.4774, -2.713, -0.0517),
                FVector(1.0));
            OffhandToolMesh->SetWorldTransform(ChiselInHandL * HandLWorld);
        }
    }
    else if (Tool == EIronMineWorkerTool::CarriedIronOre && ToolMesh && ToolMesh->IsVisible())
    {
        const FVector HandL = BodyMesh->GetSocketLocation(TEXT("hand_l"));
        const FVector HandR = BodyMesh->GetSocketLocation(TEXT("hand_r"));
        const FVector MidHands = 0.5 * (HandL + HandR);
        const FVector ActorFwd = GetActorForwardVector();
        const FVector BlockCenter = MidHands + ActorFwd * 2.0 + FVector(0.0, 0.0, 5.5);
        const FQuat BlockRot = FRotationMatrix::MakeFromXZ(ActorFwd, FVector::UpVector).ToQuat();
        ToolMesh->SetWorldLocationAndRotation(BlockCenter, BlockRot);
        ToolMesh->SetWorldScale3D(FVector(1.0f));
    }
}

void AIronMineWorker::TickWorkImpactFeedback()
{
    if (GetNetMode() == NM_DedicatedServer) return;
    const EQuarryWorkerAnimState State = static_cast<EQuarryWorkerAnimState>(ReplicatedAnimState);
    if (State != EQuarryWorkerAnimState::PickaxeMine &&
        State != EQuarryWorkerAnimState::ChiselStone)
    {
        PrevActionPhase = 0.f;
        return;
    }

    auto* Anim = Cast<UQuarryWorkerAnimInstance>(BodyMesh->GetAnimInstance());
    if (!Anim) return;
    const float Phase = Anim->GetActiveNormalizedPhase();

    auto Crossed = [&](float Trigger)
    {
        return (PrevActionPhase < Trigger && Phase >= Trigger);
    };

    bool bEmitImpact = false;
    float Pitch = 1.0f;
    float Volume = 0.48f;
    float VfxScale = 0.42f;
    if (State == EQuarryWorkerAnimState::PickaxeMine && Crossed(0.50f))
    {
        bEmitImpact = true;
        Pitch = FMath::FRandRange(1.04f, 1.20f); // Crisp metallic ring on ironstone vein
        Volume = 0.54f;
        VfxScale = 0.44f;
    }
    else if (State == EQuarryWorkerAnimState::ChiselStone && Crossed(0.45f))
    {
        bEmitImpact = true;
        Pitch = FMath::FRandRange(1.32f, 1.50f); // Sharp iron slag-chipping clink
        Volume = 0.38f;
        VfxScale = 0.28f;
    }

    PrevActionPhase = Phase;
    if (!bEmitImpact) return;

    UWorld* World = GetWorld();
    if (!World) return;
    bool bNearListener = false;
    if (APlayerController* LocalPC = World->GetFirstPlayerController())
    {
        if (APawn* P = LocalPC->GetPawn())
        {
            bNearListener = FVector::DistSquared(P->GetActorLocation(), GetActorLocation()) < FMath::Square(3500.f);
        }
    }
    if (!bNearListener) return;

    const FVector EmitPos = ImpactPoint.IsNearlyZero()
        ? (GetActorLocation() + GetActorForwardVector() * 96.0 - FVector(0.0, 0.0, 28.0))
        : FVector(ImpactPoint);

    if (OreChipVfx)
    {
        UGameplayStatics::SpawnEmitterAtLocation(World, OreChipVfx, EmitPos, GetActorRotation(), FVector(VfxScale), true);
    }
    if (PickaxeHitSfx)
    {
        ColdSteelSpatialAudio::PlayAtLocation(World, PickaxeHitSfx, EmitPos, EColdSteelAudioTier::BowAndMelee, Volume, Pitch);
    }
}
