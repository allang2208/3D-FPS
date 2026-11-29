#include "QuarryWorkerActor.h"
#include "QuarryStoneWagon.h"
#include "VillagePresentationView.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Particles/ParticleSystem.h"
#include "Sound/SoundBase.h"

namespace QuarryWorkerAssets
{
    const TCHAR* BodySK = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body.SK_Smith_Body");
    const TCHAR* CoveredMat = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials/M_Smith_Covered.M_Smith_Covered");

    // 3 visually distinct complete head + workwear combinations sharing SKM_Jason_body_Skeleton.
    const TCHAR* RoleHeads[3] = {
        TEXT("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Head.SK_Smith_Head"),
        TEXT("/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Head.SK_MasterArtisan_Head"),
        TEXT("/Game/Characters/VillageCarpenterNPC/Head/SK_Carpenter_Head.SK_Carpenter_Head"),
    };
    const TCHAR* RoleWorkwear[3] = {
        TEXT("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Outfit.SK_Smith_Outfit"),
        TEXT("/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Workwear.SK_MasterArtisan_Workwear"),
        TEXT("/Game/Characters/VillageCarpenterNPC/Outfit/SK_Carpenter_Workwear.SK_Carpenter_Workwear"),
    };

    const TCHAR* IdleAnim = TEXT("/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath.A_Smith_StandingBreath");
    const TCHAR* WalkAnim = TEXT("/Game/Characters/JasonPlayer20261003/Animations/J_MF_Unarmed_Walk_Fwd.J_MF_Unarmed_Walk_Fwd");
    const TCHAR* PickaxeMineAnim = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_PickaxeMine_Loop.A_QRY_PickaxeMine_Loop");
    const TCHAR* ChiselStoneAnim = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_ChiselStone_Loop.A_QRY_ChiselStone_Loop");
    const TCHAR* CarryStoneAnim = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_CarryStone_Walk.A_QRY_CarryStone_Walk");
    const TCHAR* DriveWagonAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_DriveWagon_Idle.A_LJ_DriveWagon_Idle");
    // Calibrated to exact SM_TavernStool (46 cm) + SM_TavernTable (76 cm) for BOTH Village Tavern & WorkerShelter 1F Mess Hall!
    const TCHAR* SitTavernAnim = TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_SitTavern_Relaxed.A_LJ_SitTavern_Relaxed");

    const TCHAR* PickaxeSM = TEXT("/Game/Items/ProductionTools/RusticPickaxe20260919/SM_RusticPickaxe.SM_RusticPickaxe");
    const TCHAR* HammerSM = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonHammer.SM_QRY_MasonHammer");
    const TCHAR* ChiselSM = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonChisel.SM_QRY_MasonChisel");
    const TCHAR* CarriedStoneSM = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_CarriedStoneBlock.SM_QRY_CarriedStoneBlock");
    const TCHAR* StoneChipVfx = TEXT("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Destruction/P_Destruction_Concrete.P_Destruction_Concrete");
    const TCHAR* PickaxeHitSfx = TEXT("/Game/EasyBuildingSystem/Audio/Sounds/Interactions/Mining/SC_Pickaxe_Hit.SC_Pickaxe_Hit");

    constexpr float MaxDrawDistCm = 16000.f;
}

AQuarryWorker::AQuarryWorker()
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
    // Workwear boot soles extend to Z=-2.69 cm below skeleton origin -> +2.8 cm lift (-85.2 cm) seats soles 0.0 cm flush on ground!
    BodyMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -85.2f), FRotator(0.f, -90.f, 0.f));
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodyMesh->SetGenerateOverlapEvents(false);
    BodyMesh->SetReceivesDecals(false);
    // Expanded bounds + URO off (only 3 workers in world): eliminates frustum-cull pop-out & guarantees frame-exact hammer strikes!
    BodyMesh->SetBoundsScale(1.65f);
    BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    BodyMesh->bEnableUpdateRateOptimizations = false;
    BodyMesh->LDMaxDrawDistance = QuarryWorkerAssets::MaxDrawDistCm;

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
        Comp->LDMaxDrawDistance = QuarryWorkerAssets::MaxDrawDistCm;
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
        Comp->LDMaxDrawDistance = QuarryWorkerAssets::MaxDrawDistCm;
        Comp->SetVisibility(false);
        return Comp;
    };

    ToolMesh = MakeTool(TEXT("ToolMesh"));
    OffhandToolMesh = MakeTool(TEXT("OffhandToolMesh"));
}

void AQuarryWorker::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AQuarryWorker, WorkerRole);
    DOREPLIFETIME(AQuarryWorker, ReplicatedAnimState);
    DOREPLIFETIME(AQuarryWorker, ReplicatedTool);
    DOREPLIFETIME(AQuarryWorker, ReplicatedMoveSpeed);
    DOREPLIFETIME(AQuarryWorker, ReplicatedWorkTempo);
    DOREPLIFETIME(AQuarryWorker, bRestingIndoors);
    DOREPLIFETIME(AQuarryWorker, ImpactPoint);
    DOREPLIFETIME(AQuarryWorker, MountedWagon);
}

void AQuarryWorker::BeginPlay()
{
    Super::BeginPlay();
    ApplyAppearanceAndAnims();
    ApplyToolAndVisibility();
    UpdateRayTracingVisibility(true);
}

void AQuarryWorker::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (AQuarryStoneWagon* OldWagon = TickPrereqWagon.Get())
    {
        RemoveTickPrerequisiteActor(OldWagon);
    }
    TickPrereqWagon.Reset();
    Super::EndPlay(EndPlayReason);
}

void AQuarryWorker::InitializeRole(EQuarryWorkerRole InRole)
{
    if (!HasAuthority()) return;
    WorkerRole = static_cast<uint8>(InRole);
    ActionRateScale = (WorkerRole == 0) ? 1.0f : (0.97f + 0.05f * float(WorkerRole));
    ApplyAppearanceAndAnims();
    ApplyToolAndVisibility();
    ForceNetUpdate();
}

void AQuarryWorker::SetServerPresentation(EQuarryWorkerAnimState InAnim, EQuarryWorkerTool InTool,
    float InSpeedCmPerSec, bool bInRestingIndoors, const FVector& InImpactPoint, AQuarryStoneWagon* InMountedWagon)
{
    if (!HasAuthority()) return;
    const uint8 NextAnim = static_cast<uint8>(InAnim);
    const uint8 NextTool = static_cast<uint8>(InTool);
    const bool bMajorChange =
        (ReplicatedAnimState != NextAnim) ||
        (ReplicatedTool != NextTool) ||
        (bRestingIndoors != bInRestingIndoors) ||
        (MountedWagon.Get() != InMountedWagon);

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

    // Crisp 10 Hz movement replication while walking freely; drop to 1 Hz when stationary/seated/mounted.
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

void AQuarryWorker::OnRep_ReplicatedMovement()
{
    if (HasAuthority())
    {
        Super::OnRep_ReplicatedMovement();
        return;
    }
    // When mounted on the Stone Wagon, UpdateMountedSeatTransform() locks us 0.0 mm onto DriverSeatAnchor every frame.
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
        bHasClientRepTarget = true;
    }
}

void AQuarryWorker::OnRep_WorkerRole()
{
    ActionRateScale = (WorkerRole == 0) ? 1.0f : (0.97f + 0.05f * float(WorkerRole));
    ApplyAppearanceAndAnims();
    ApplyToolAndVisibility();
}

void AQuarryWorker::OnRep_WorkState()
{
    ApplyToolAndVisibility();
    // Guard same-bunch dismount ordering: if ReplicatedMovement arrived before MountedWagon cleared, sync now!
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
                bHasClientRepTarget = true;
            }
        }
        bWasMountedOnClient = bNowMounted;
    }
}

void AQuarryWorker::ApplyAppearanceAndAnims()
{
    const uint8 ClampedRole = FMath::Clamp<uint8>(WorkerRole, 0, 2);
    if (bAppearanceApplied && AppliedRole == ClampedRole) return;

    USkeletalMesh* BodySK = LoadObject<USkeletalMesh>(nullptr, QuarryWorkerAssets::BodySK);
    USkeletalMesh* HeadSK = LoadObject<USkeletalMesh>(nullptr, QuarryWorkerAssets::RoleHeads[ClampedRole]);
    USkeletalMesh* WearSK = LoadObject<USkeletalMesh>(nullptr, QuarryWorkerAssets::RoleWorkwear[ClampedRole]);
    if (!BodySK)
    {
        UE_LOG(LogTemp, Error, TEXT("QUARRY_WORKER role=%u missing BodySK"), ClampedRole);
        return;
    }

    BodyMesh->SetSkeletalMeshAsset(BodySK);
    // Armpit/torso masking so bare SK_Smith_Body never pokes through long-sleeve work shirts during mining/chiseling!
    if (UMaterialInterface* Covered = LoadObject<UMaterialInterface>(nullptr, QuarryWorkerAssets::CoveredMat))
    {
        BodyMesh->SetMaterial(0, Covered);
        BodyMesh->SetMaterial(3, Covered);
    }
    if (HeadSK)
    {
        HeadMesh->SetSkeletalMeshAsset(HeadSK);
        HeadMesh->SetLeaderPoseComponent(BodyMesh);
        HeadMesh->SetComponentTickEnabled(false);
    }
    else
    {
        UE_LOG(LogTemp, Error, TEXT("QUARRY_WORKER role=%u missing HeadSK: %s"), ClampedRole, QuarryWorkerAssets::RoleHeads[ClampedRole]);
    }
    if (WearSK)
    {
        WorkwearMesh->SetSkeletalMeshAsset(WearSK);
        WorkwearMesh->SetLeaderPoseComponent(BodyMesh);
        WorkwearMesh->SetComponentTickEnabled(false);
    }
    else
    {
        UE_LOG(LogTemp, Error, TEXT("QUARRY_WORKER role=%u missing WearSK: %s"), ClampedRole, QuarryWorkerAssets::RoleWorkwear[ClampedRole]);
    }

    BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    BodyMesh->SetAnimInstanceClass(UQuarryWorkerAnimInstance::StaticClass());
    if (auto* Anim = Cast<UQuarryWorkerAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        Anim->IdleClip = LoadObject<UAnimSequence>(nullptr, QuarryWorkerAssets::IdleAnim);
        Anim->WalkClip = LoadObject<UAnimSequence>(nullptr, QuarryWorkerAssets::WalkAnim);
        Anim->PickaxeMineClip = LoadObject<UAnimSequence>(nullptr, QuarryWorkerAssets::PickaxeMineAnim);
        Anim->ChiselStoneClip = LoadObject<UAnimSequence>(nullptr, QuarryWorkerAssets::ChiselStoneAnim);
        Anim->CarryStoneWalkClip = LoadObject<UAnimSequence>(nullptr, QuarryWorkerAssets::CarryStoneAnim);
        Anim->DriveWagonClip = LoadObject<UAnimSequence>(nullptr, QuarryWorkerAssets::DriveWagonAnim);
        Anim->SitTavernClip = LoadObject<UAnimSequence>(nullptr, QuarryWorkerAssets::SitTavernAnim);
    }

    PickaxeMeshAsset = LoadObject<UStaticMesh>(nullptr, QuarryWorkerAssets::PickaxeSM);
    HammerMeshAsset = LoadObject<UStaticMesh>(nullptr, QuarryWorkerAssets::HammerSM);
    ChiselMeshAsset = LoadObject<UStaticMesh>(nullptr, QuarryWorkerAssets::ChiselSM);
    StoneBlockMeshAsset = LoadObject<UStaticMesh>(nullptr, QuarryWorkerAssets::CarriedStoneSM);
    StoneChipVfx = LoadObject<UParticleSystem>(nullptr, QuarryWorkerAssets::StoneChipVfx);
    PickaxeHitSfx = LoadObject<USoundBase>(nullptr, QuarryWorkerAssets::PickaxeHitSfx);

    bAppearanceApplied = true;
    AppliedRole = ClampedRole;
}

void AQuarryWorker::ApplyToolAndVisibility()
{
    const bool bVisible = !bRestingIndoors;
    SetActorHiddenInGame(!bVisible);
    Capsule->SetCollisionEnabled(bVisible ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
    BodyMesh->SetVisibility(bVisible);
    HeadMesh->SetVisibility(bVisible);
    WorkwearMesh->SetVisibility(bVisible);

    const EQuarryWorkerTool Tool = static_cast<EQuarryWorkerTool>(ReplicatedTool);
    UStaticMesh* Primary = nullptr;
    UStaticMesh* Offhand = nullptr;
    if (bVisible)
    {
        if (Tool == EQuarryWorkerTool::Pickaxe)
        {
            Primary = PickaxeMeshAsset;
        }
        else if (Tool == EQuarryWorkerTool::MasonHammerAndChisel)
        {
            Primary = HammerMeshAsset;
            Offhand = ChiselMeshAsset;
        }
        else if (Tool == EQuarryWorkerTool::CarriedStoneBlock)
        {
            Primary = StoneBlockMeshAsset;
        }
    }

    if (Primary)
    {
        if (ToolMesh->GetStaticMesh() != Primary) ToolMesh->SetStaticMesh(Primary);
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

void AQuarryWorker::UpdateRayTracingVisibility(bool bForce)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (!bForce && Now < NextWorkerRTCheckAt) return;
    NextWorkerRTCheckAt = Now + 0.5;

    static const auto* RTDistCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.ResidentRayTracingDistCm"));
    const float LimitCm = RTDistCVar ? RTDistCVar->GetFloat() : 1800.f;
    bool bWantRT = !bRestingIndoors;
    if (bWantRT && LimitCm > 0.f)
    {
        bool bHasView = false;
        const double Dist = VillagePresentationView::Distance(*World, GetActorLocation(), 0., &bHasView);
        const double Cutoff = bWorkerRTVisible ? (double(LimitCm) + 300.) : double(LimitCm);
        bWantRT = bHasView && Dist <= Cutoff;
    }
    if (bForce || bWantRT != bWorkerRTVisible)
    {
        bWorkerRTVisible = bWantRT;
        for (USkeletalMeshComponent* Comp : { BodyMesh.Get(), HeadMesh.Get(), WorkwearMesh.Get() })
            if (Comp) Comp->SetVisibleInRayTracing(bWantRT);
    }
}

void AQuarryWorker::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bAppearanceApplied)
    {
        ApplyAppearanceAndAnims();
    }
    UpdateRayTracingVisibility(false);

    if (bRestingIndoors) return;

    UpdateMountedSeatTransform();

    if (!HasAuthority() && !MountedWagon.IsValid() && bHasClientRepTarget)
    {
        const float InterpDt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
        const FVector SmoothLoc = FMath::VInterpTo(GetActorLocation(), ClientRepTargetLoc, InterpDt, 10.f);
        const FRotator SmoothRot = FMath::RInterpTo(GetActorRotation(), ClientRepTargetRot, InterpDt, 12.f);
        SetActorLocationAndRotation(SmoothLoc, SmoothRot);
    }

    if (auto* Anim = Cast<UQuarryWorkerAnimInstance>(BodyMesh->GetAnimInstance()))
    {
        const float EffectiveRate = ActionRateScale * FMath::Clamp(ReplicatedWorkTempo, 0.85f, 1.35f);
        Anim->SetAnimInputs(static_cast<EQuarryWorkerAnimState>(ReplicatedAnimState), ReplicatedMoveSpeed, EffectiveRate);
    }

    if (GetNetMode() != NM_DedicatedServer && BodyMesh && BodyMesh->WasRecentlyRendered(0.35f))
    {
        UpdateDynamicToolTransform();
    }
    TickWorkImpactFeedback();
}

void AQuarryWorker::UpdateMountedSeatTransform()
{
    AQuarryStoneWagon* Wagon = MountedWagon.Get();
    if (TickPrereqWagon.Get() != Wagon)
    {
        if (AQuarryStoneWagon* OldWagon = TickPrereqWagon.Get())
        {
            RemoveTickPrerequisiteActor(OldWagon);
        }
        if (IsValid(Wagon))
        {
            AddTickPrerequisiteActor(Wagon);
        }
        TickPrereqWagon = Wagon;
    }
    if (!IsValid(Wagon) || !Wagon->GetDriverSeatAnchor()) return;

    const FTransform SeatTf = Wagon->GetDriverSeatAnchor()->GetComponentTransform();
    // Synced with BodyMesh Z=-85.2 (+2.8 cm sole calibration): drop anchor Z 37.0 -> 34.2 so hips & reins stay 0.0 mm calibrated!
    const FVector WorldPos = SeatTf.TransformPosition(FVector(-6.0, 0.0, 34.2));
    SetActorLocationAndRotation(WorldPos, SeatTf.Rotator());
    if (GetNetMode() != NM_DedicatedServer && BodyMesh && BodyMesh->WasRecentlyRendered(0.35f))
    {
        Wagon->RefreshDynamicReins();
    }
}

void AQuarryWorker::UpdateDynamicToolTransform()
{
    if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) return;

    const EQuarryWorkerTool Tool = static_cast<EQuarryWorkerTool>(ReplicatedTool);
    if (Tool == EQuarryWorkerTool::Pickaxe && ToolMesh && ToolMesh->IsVisible())
    {
        // QuarryCamp-R1 audited rigid hand_r socket transform measured directly from SM_RusticPickaxe LOD0 vertices
        // (authored-quarry-ops-r1.json: 0.000mm grip drift, exact FitShaft finger curl on both hands!).
        const FTransform HandRWorld = BodyMesh->GetSocketTransform(TEXT("hand_r"), RTS_World);
        static const FTransform PickaxeInHandR(
            FQuat(-0.338, 0.118653, 0.877201, -0.319682).GetNormalized(),
            FVector(-9.1242, 2.5224, 1.0574),
            FVector(1.0));
        ToolMesh->SetWorldTransform(PickaxeInHandR * HandRWorld);
    }
    else if (Tool == EQuarryWorkerTool::MasonHammerAndChisel)
    {
        if (ToolMesh && ToolMesh->IsVisible())
        {
            // QuarryCamp-R5 audited SM_QRY_MasonHammer coaxial hand_r transform (authored-quarry-ops-r1.json: 0.000mm impact err, 0 wrist kink).
            const FTransform HandRWorld = BodyMesh->GetSocketTransform(TEXT("hand_r"), RTS_World);
            static const FTransform HammerInHandR(
                FQuat(-0.612194, 0.101275, 0.777669, -0.100956).GetNormalized(),
                FVector(-6.456, 3.1618, 0.0763),
                FVector(1.0));
            ToolMesh->SetWorldTransform(HammerInHandR * HandRWorld);
        }
        if (OffhandToolMesh && OffhandToolMesh->IsVisible())
        {
            // QuarryCamp-R5 audited SM_QRY_MasonChisel rigid hand_l transform (authored-quarry-ops-r1.json).
            const FTransform HandLWorld = BodyMesh->GetSocketTransform(TEXT("hand_l"), RTS_World);
            static const FTransform ChiselInHandL(
                FQuat(-0.942685, -0.239617, -0.228104, -0.043553).GetNormalized(),
                FVector(6.4774, -2.713, -0.0517),
                FVector(1.0));
            OffhandToolMesh->SetWorldTransform(ChiselInHandL * HandLWorld);
        }
    }
    else if (Tool == EQuarryWorkerTool::CarriedStoneBlock && ToolMesh && ToolMesh->IsVisible())
    {
        // Two-handed waist carry of SM_QRY_CarriedStoneBlock (24x38x20 cm): palms cleanly outside +-20.2 cm,
        // +2.0 cm forward, +5.5 cm up from mid-hands (synced 1:1 with QuarryCamp-R5 2-pass A_QRY_CarryStone_Walk!).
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

void AQuarryWorker::TickWorkImpactFeedback()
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
        Pitch = FMath::FRandRange(0.90f, 1.08f);
        Volume = 0.52f;
        VfxScale = 0.48f;
    }
    else if (State == EQuarryWorkerAnimState::ChiselStone && Crossed(0.45f))
    {
        bEmitImpact = true;
        Pitch = FMath::FRandRange(1.22f, 1.42f);
        Volume = 0.36f;
        VfxScale = 0.26f;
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
        ? (GetActorLocation() + GetActorForwardVector() * 85.0 + FVector(0.0, 0.0, 22.0))
        : FVector(ImpactPoint);

    if (StoneChipVfx)
    {
        UGameplayStatics::SpawnEmitterAtLocation(World, StoneChipVfx, EmitPos, GetActorRotation(), FVector(VfxScale), true);
    }
    if (PickaxeHitSfx)
    {
        UGameplayStatics::PlaySoundAtLocation(World, PickaxeHitSfx, EmitPos, Volume, Pitch);
    }
}
