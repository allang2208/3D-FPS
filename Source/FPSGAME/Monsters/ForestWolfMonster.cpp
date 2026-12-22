#include "ForestWolfMonster.h"

#include "FPSCombatHealthComponent.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterTargeting.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "QuadrupedAnimationTemplate.h"
#include "ZombieDogAppearanceComponent.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
constexpr TCHAR ForestWolfAnimSetPath[]        = TEXT("/Game/Monsters/ForestWolf/DA_ForestWolf_AnimSet.DA_ForestWolf_AnimSet");
constexpr TCHAR ForestWolfMeshPath[]           = TEXT("/Game/Monsters/ForestWolf/SK_ForestWolf.SK_ForestWolf");
constexpr TCHAR ForestWolfSoftCorpseDataPath[] = TEXT("/Game/Monsters/ForestWolf/SoftCorpse/DA_ForestWolf_SoftCorpse.DA_ForestWolf_SoftCorpse");
constexpr TCHAR ForestWolfSoftCorpseMeshPath[] = TEXT("/Game/Monsters/ForestWolf/SoftCorpse/SK_ForestWolf_SoftCorpse.SK_ForestWolf_SoftCorpse");

constexpr const TCHAR* ForestWolfAnimPaths[] = {
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_Idle.A_ForestWolf_Idle"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_Walk.A_ForestWolf_Walk"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_Trot.A_ForestWolf_Trot"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_Run.A_ForestWolf_Run"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_WalkTurnLeft.A_ForestWolf_WalkTurnLeft"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_WalkTurnRight.A_ForestWolf_WalkTurnRight"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_RunTurnLeft.A_ForestWolf_RunTurnLeft"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_RunTurnRight.A_ForestWolf_RunTurnRight"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_TurnInPlaceLeft.A_ForestWolf_TurnInPlaceLeft"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_TurnInPlaceRight.A_ForestWolf_TurnInPlaceRight"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_IdleAlert.A_ForestWolf_IdleAlert"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_Howl.A_ForestWolf_Howl"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_AttackBite.A_ForestWolf_AttackBite"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_AttackRunBite.A_ForestWolf_AttackRunBite"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_AttackPounce.A_ForestWolf_AttackPounce"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_AttackClaw.A_ForestWolf_AttackClaw"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_ER_DoubleSnapBite.A_ForestWolf_ER_DoubleSnapBite"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_ER_RearSlamStrike.A_ForestWolf_ER_RearSlamStrike"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_ER_DashCarveBite.A_ForestWolf_ER_DashCarveBite"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_HitFront.A_ForestWolf_HitFront"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_HitLeft.A_ForestWolf_HitLeft"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_HitRight.A_ForestWolf_HitRight"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_StunLoop.A_ForestWolf_StunLoop"),
    TEXT("/Game/Monsters/ForestWolf/Animations/A_ForestWolf_Death.A_ForestWolf_Death"),
};

// UE CharacterMovement MIN_FLOOR_DIST (~2.15 cm) compensation so all 4 paws sit flush on terrain.
constexpr float ForestWolfFloorFlushBiasCm = 2.15f;

// Opening mortal shock recoil & balance-loss lead-in (0.24s) for optional legacy Scheme C rigid ragdoll mode.
constexpr float ForestWolfDeathRagdollLeadSeconds = 0.24f;

TAutoConsoleVariable<int32> CVarForestWolfDeathMode(
    TEXT("fps.ForestWolf.DeathMode"), 0,
    TEXT("ForestWolf death physics mode: 0 = Scheme X (Rhythmic AVP Fox Lead-In -> M14SoftBodyDeath XPBD, default), 1 = Legacy Scheme C Chaos rigid ragdoll."),
    ECVF_Default);

TAutoConsoleVariable<int32> CVarForestWolfDeathRagdoll(
    TEXT("fps.ForestWolf.DeathRagdoll"), 1,
    TEXT("Toggle Chaos rigid ragdoll when fps.ForestWolf.DeathMode=1 (1=Ragdoll, 0=Animated fallback)."),
    ECVF_Default);

bool IsForestWolfDedicatedServer(const AActor* Actor)
{
    if (IsRunningDedicatedServer()) return true;
    if (!Actor) return false;
    if (Actor->GetNetMode() == NM_DedicatedServer) return true;
    if (const UWorld* W = Actor->GetWorld())
    {
        if (const UGameInstance* GI = W->GetGameInstance())
        {
            return GI->IsDedicatedServerInstance();
        }
    }
    return false;
}
} // namespace

AForestWolfMonster::AForestWolfMonster(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    MonsterDisplayName = FText::FromString(TEXT("森林狼"));
    Level = 6;
    Rank = EMonsterRank::Normal;
    ExperienceReward = 240;

    MaxHealth = 240.f;
    Health = MaxHealth;
    PhysicalDefense = 18.f;
    MagicDefense = 10.f;
    CriticalResistance = 12.f;

    WalkSpeed = 100.f;
    ChaseSpeed = 450.f; // Matches authored 2.22 Hz rotary gallop speed (450 cm/s)
    AggroRadius = 1800.f;  // Miner standard aggro/leash radii
    LeashRadius = 3600.f;
    bUsePredictiveHunting = true;
    // Direct apex-predator charge: disable AWolfMonster's inherited 1.7 m sideways APS arc detour
    // so ForestWolf sprints dead-straight at its prey instead of swerving and recalibrating every repath!
    ArcPathing.ArcStrength = 0.f;
    ArcPathing.ArcMidPoints = 0;
    ArcPathing.LaneOffset = 0.f;

    // First-Person Readable Quadruped Combat Spacing (+25% ForestWolf Pilot Standard):
    // Wolf snout & extended paw reach ~82..120 cm ahead of capsule center; engaging at 280 + TargetR (~314-322 cm)
    // and holding at 255 cm (min stand-off 194-202 cm) frames the entire wolf & every telegraph with ZERO camera clipping!
    BiteTriggerRange = 280.f;
    BiteContactSlack = 55.f;
    BiteContactAngle = 145.f;
    ContactRadius = 38.f;
    BiteWindup = 0.f;      // Authored Bite/RunBite/Claw clips contain full anticipation -> zero IdleAlert freeze!
    BiteRecovery = 0.08f;  // Authored clips already finish in smooth recovery -> zero post-bite zone-out!
    BiteCooldown = 1.05f;
    MeleeCameraClearance = 126.f; // SelfR(34) + TargetR(34..42) + 126 = 194..202 cm min center-to-center stand-off (+25%)!

    // High-Arc Pass-Through Predator Pounce (78f / 1.30s: 0.00..0.28s coiled load, 0.28..0.76s soaring pass-through jump):
    // Ignores target pawn collision mid-air to arc OVER/THROUGH target and land ~1.75 m behind them, while blocking all walls/floors!
    PounceMinRange = 365.f;
    PounceMaxRange = 760.f;
    PounceWindup = 0.f;    // Zero IdleAlert pause; launches directly into 0.28s deep crouch!
    PounceRecovery = 0.12f;
    PounceCooldown = 3.2f;
    PounceTravelStart = 0.28f;
    PounceTravelEnd = 0.76f;
    PounceArcHeight = 98.f; // ~1.22 m total apex (with +25 cm local pelvis surge) + indoor ceiling-adaptive fallback!
    PounceStandOff = 185.f; // Wall-backed fallback stand-off if no walkable space exists behind victim!
    PounceOvershootDistance = 175.f;
    PounceContactReach = 175.f;
    PounceContactAngle = 150.f;
    HuntingHeightTolerance = 145.f; // Matches Miner ramp/stair vertical reach parity!

    // Scheme X: play 50% (~0.99s) of rhythmic AVP Fox death (fast hit snap -> pain yelp -> stagger hang -> gravity flank slam)
    // before handing off to continuous M14SoftBodyDeath tetrahedral XPBD flesh collapse onto any floor/slope/stairs!
    DeathAnimationFraction = 0.50f;
    WoundAppearance->bEnabled = false;

    Tags.Add(TEXT("ForestWolf"));

    // Reuse Nurse navigation clearance profile so no NavMesh rebuild is required.
    auto* Move = GetCharacterMovement();
    Move->MaxWalkSpeed = ChaseSpeed;
    Move->RotationRate = FRotator(0.f, 280.f, 0.f);
    auto& Agent = Move->GetNavAgentPropertiesRef();
    Agent.AgentRadius = 34.f;
    Agent.AgentHeight = 184.f;
    Agent.AgentStepHeight = 40.f;
    Move->SetUpdateNavAgentWithOwnersCollisions(false);
}

void AForestWolfMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AForestWolfMonster, ActiveMeleeVariant);
    DOREPLIFETIME(AForestWolfMonster, ActivePounceArcHeight);
    DOREPLIFETIME(AForestWolfMonster, bPouncePassThroughActive);
    DOREPLIFETIME(AForestWolfMonster, ReplicatedDeathHitZone);
    DOREPLIFETIME(AForestWolfMonster, ReplicatedDeathImpulseDir);
}

void AForestWolfMonster::EnsureAnimationSetLoaded()
{
    if (!AnimationSet)
    {
        AnimationSet = LoadObject<UQuadrupedAnimationSet>(nullptr, ForestWolfAnimSetPath);
    }
}

void AForestWolfMonster::AlignVisual()
{
    EnsureAnimationSetLoaded();
    Super::AlignVisual();
    if (AnimationSet && AnimationSet->ReferenceMesh)
    {
        const FBoxSphereBounds Bounds = AnimationSet->ReferenceMesh->GetBounds();
        const float MeshBottomZ = Bounds.Origin.Z - Bounds.BoxExtent.Z;
        const float HalfHeight = GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight();
        GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -HalfHeight - MeshBottomZ - ForestWolfFloorFlushBiasCm));
    }
}

void AForestWolfMonster::OnConstruction(const FTransform& Transform)
{
    EnsureAnimationSetLoaded();
    Super::OnConstruction(Transform);
}

void AForestWolfMonster::BeginPlay()
{
    EnsureAnimationSetLoaded();
    Super::BeginPlay();
    if (UCapsuleComponent* Cap = GetCapsuleComponent())
    {
        SavedPouncePawnResponse = Cap->GetCollisionResponseToChannel(ECC_Pawn);
        if (bPouncePassThroughActive)
        {
            ApplyPouncePassThroughCollision(true);
        }
    }
    if (USkeletalMeshComponent* M = GetMesh())
    {
        // URO + visibility-gated animation ticking matches AshenHornbearer budget on clients & dedicated servers
        // while keeping analytical HuntingContact() & Mouth() snout coordinates 100% accurate!
        M->bEnableUpdateRateOptimizations = true;
        M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    }
    if (CorpseRagdoll)
    {
        // Always present Scheme X M14SoftBodyDeath (or animated fallback) on remote multiplayer clients too.
        CorpseRagdoll->bAllowClientPresentation = true;
    }
}

bool AForestWolfMonster::ShouldPlaySoftDeathLeadIn() const
{
    if (UsesCustomSchemeCDeath()) return false;
    // Grounded wolves play the 0.99s rhythmic shock->stagger->crash lead-in before XPBD;
    // airborne pounce kills drop straight into XPBD gravity!
    const UCharacterMovementComponent* Move = GetCharacterMovement();
    return !Move || (!Move->IsFalling() && !Move->IsFlying());
}

bool AForestWolfMonster::UsesCustomSchemeCDeath() const
{
    return CVarForestWolfDeathMode.GetValueOnGameThread() == 1;
}

void AForestWolfMonster::EndPlay(const EEndPlayReason::Type Reason)
{
    bPendingRestorePouncePawnCollision = false;
    bPouncePassThroughActive = false;
    ApplyPouncePassThroughCollision(false);
    ReleaseDeathRagdollBudget();
    Super::EndPlay(Reason);
}

float AForestWolfMonster::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    if (HasAuthority() && !Dead() && Damage > 0.f)
    {
        FName KillingBone = NAME_None;
        FVector ImpulseDir = GetActorRightVector();
        if (Event.IsOfType(FPointDamageEvent::ClassID))
        {
            const auto& PtEv = static_cast<const FPointDamageEvent&>(Event);
            KillingBone = PtEv.HitInfo.BoneName;
            if (!PtEv.ShotDirection.IsNearlyZero())
            {
                ImpulseDir = PtEv.ShotDirection.GetSafeNormal();
            }
        }
        else
        {
            const AActor* Src = (EventInstigator && EventInstigator->GetPawn())
                ? static_cast<AActor*>(EventInstigator->GetPawn().Get()) : Causer;
            if (IsValid(Src))
            {
                ImpulseDir = (GetActorLocation() - Src->GetActorLocation()).GetSafeNormal2D();
            }
        }
        ReplicatedDeathHitZone = static_cast<uint8>(MonsterRagdollPhysics::ClassifyHitZone(KillingBone));
        ReplicatedDeathImpulseDir = ImpulseDir.GetSafeNormal();
    }
    return Super::TakeDamage(Damage, Event, EventInstigator, Causer);
}

void AForestWolfMonster::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    TickPendingPounceCollisionRestore(DeltaSeconds);
    if (UsesCustomSchemeCDeath() && Dead() && bDeathPresentationStarted && !bDeathRagdollFrozen)
    {
        TickDeathRagdollLocal(FMath::Max(0.f, DeltaSeconds));
    }
}

void AForestWolfMonster::OnDeathPresentationStarted()
{
    if (!UsesCustomSchemeCDeath()) return;
    if (bDeathPresentationStarted) return;
    bDeathPresentationStarted = true;
    DeathPresentationElapsed = 0.f;

    if (UCharacterMovementComponent* Move = GetCharacterMovement())
    {
        Move->StopMovementImmediately();
        Move->DisableMovement();
        Move->SetComponentTickEnabled(false);
    }
    if (UCapsuleComponent* Cap = GetCapsuleComponent())
    {
        Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }

    // Dedicated server runs ZERO corpse physics or death animations!
    if (IsForestWolfDedicatedServer(this))
    {
        if (GetMesh())
        {
            GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            GetMesh()->SetComponentTickEnabled(false);
        }
        bDeathRagdollFrozen = true;
        SetActorTickEnabled(false);
        return;
    }

    if (USkeletalMeshComponent* M = GetMesh())
    {
        M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        M->bEnableUpdateRateOptimizations = false;
        M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        if (M->DoesSocketExist(TEXT("pelvis")))
        {
            PrevDeathPelvisWorld = M->GetSocketTransform(TEXT("pelvis"));
            bHavePrevDeathPelvis = true;
        }
    }
    RecordedDeathPelvisVel = GetVelocity().GetClampedToMaxSize(320.f);
    RecordedDeathPelvisAngVel = FVector::ZeroVector;

    if (auto* Anim = Animation())
    {
        Anim->PlayTemplateAction(TEXT("Death"), true);
        Anim->SetActionTime(0.f);
    }
}

void AForestWolfMonster::ReleaseDeathRagdollBudget()
{
    if (!bDeathBudgetOwned) return;
    bDeathBudgetOwned = false;
    if (UWorld* World = GetWorld())
    {
        if (UHumanoidRagdollBudget* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
        {
            Budget->Release(this);
        }
    }
}

void AForestWolfMonster::StartDeathRagdollLocal()
{
    if (bDeathRagdollActive || bDeathRagdollFrozen || bDeathRagdollFallback
        || IsForestWolfDedicatedServer(this) || !GetWorld())
    {
        return;
    }

    if (!bUseRagdoll || CVarForestWolfDeathRagdoll.GetValueOnGameThread() == 0)
    {
        bDeathRagdollFallback = true;
        return;
    }

    USkeletalMeshComponent* M = GetMesh();
    UPhysicsAsset* PA = M ? M->GetPhysicsAsset() : nullptr;
    if (!M || !PA || PA->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE || PA->ConstraintSetup.IsEmpty())
    {
        bDeathRagdollFallback = true;
        return;
    }

    DeathSimulatedBodyCount = PA->SkeletalBodySetups.Num();
    if (UHumanoidRagdollBudget* Budget = GetWorld()->GetSubsystem<UHumanoidRagdollBudget>())
    {
        if (!Budget->Acquire(this, DeathSimulatedBodyCount, true))
        {
            bDeathRagdollFallback = true;
            return;
        }
        bDeathBudgetOwned = true;
    }

    MonsterRagdollPhysics::PrepareMeshForRagdoll(M);
    MonsterRagdollPhysics::ForceEvaluatePose(M);
    M->SetForcedLOD(1);
    M->SetBoundsScale(2.8f);
    M->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    M->SetCollisionProfileName(TEXT("Ragdoll"));
    M->SetCollisionObjectType(ECC_Pawn);
    M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    M->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    M->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    M->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    M->UpdateKinematicBonesToAnim(
        M->GetComponentSpaceTransforms(),
        ETeleportType::TeleportPhysics,
        false,
        EAllowKinematicDeferral::DisallowDeferral);

    MonsterRagdollPhysics::AlignContainerRoot(M, TEXT("pelvis"));

    // UE 5.8 safety: toggle per-shape collision ONLY via SetShapeCollisionEnabled (never Body->SetCollisionEnabled!)
    for (const USkeletalBodySetup* Setup : PA->SkeletalBodySetups)
    {
        if (!Setup) continue;
        FBodyInstance* Body = M->GetBodyInstance(Setup->BoneName);
        if (!Body || !Body->IsValidBodyInstance()) continue;
        const int32 ShapeCount = Setup->AggGeom.GetElementCount();
        const ECollisionEnabled::Type ShapeMode = (Setup->BoneName == TEXT("root"))
            ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics;
        for (int32 S = 0; S < ShapeCount; ++S)
        {
            Body->SetShapeCollisionEnabled(S, ShapeMode, false);
        }
        Body->UpdatePhysicsFilterData();
    }

    const FMonsterRagdollTuningProfile Profile = MonsterRagdollPhysics::MakeCanineCorpseProfile(52.f);
    MonsterRagdollPhysics::ApplyCorpsePhysicsTuning(M, TEXT("pelvis"), Profile, DeathMuscleDecay);
    if (DeathMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
    }

    M->SetEnableGravity(true);
    M->bPauseAnims = true;
    M->bUpdateJointsFromAnimation = false;
    M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    M->SetAllBodiesSimulatePhysics(true);
    M->SetSimulatePhysics(true);
    M->SetAllBodiesPhysicsBlendWeight(1.0f);
    if (DeathMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
    }

    // Align handoff momentum + roll torque (`Up x ToppleDir`) with the opening right-side collapse!
    const FVector RightDir = GetActorRightVector().GetSafeNormal2D();
    FVector ImpulseDir = FVector(ReplicatedDeathImpulseDir).GetSafeNormal2D();
    if (ImpulseDir.IsNearlyZero() || FVector::DotProduct(ImpulseDir, RightDir) < 0.15f)
    {
        ImpulseDir = (RightDir * 0.85f + ImpulseDir * 0.35f).GetSafeNormal2D();
        if (ImpulseDir.IsNearlyZero()) ImpulseDir = RightDir;
    }
    const FVector LaunchVel = (RecordedDeathPelvisVel * 0.72f + ImpulseDir * 68.f + FVector(0.f, 0.f, -50.f)).GetClampedToMaxSize(260.f);
    const FVector RollAxis = FVector::CrossProduct(FVector::UpVector, ImpulseDir).GetSafeNormal();
    const FVector LaunchAngVel = (RecordedDeathPelvisAngVel * 0.50f + RollAxis * 0.55f).GetClampedToMaxSize(1.85f);

    UAnimSequence* DeathClipObj = AnimationSet ? AnimationSet->FindSequence(TEXT("Death")) : nullptr;
    MonsterRagdollPhysics::BeginPerBoneHandoff(
        M,
        TEXT("pelvis"),
        DeathClipObj,
        ForestWolfDeathRagdollLeadSeconds,
        LaunchVel,
        LaunchAngVel,
        static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone),
        DeathRagdollHandoff);

    bDeathRagdollActive = true;
    DeathRagdollAge = 0.f;
    DeathRagdollProbeAccum = 0.f;
    DeathRagdollStableAge = 0.f;
}

void AForestWolfMonster::TickDeathRagdollLocal(float DeltaSeconds)
{
    USkeletalMeshComponent* M = GetMesh();
    if (!M || bDeathRagdollFrozen) return;

    DeathPresentationElapsed += DeltaSeconds;

    // Phase 1: Dramatic opening mortal buckle & lateral tip (0.00..0.44s) — sample Death V2 & record pelvis momentum
    if (!bDeathRagdollActive && !bDeathRagdollFallback)
    {
        const float ClipLen = FMath::Max(0.1f, ClipLength(TEXT("Death")));
        if (auto* Anim = Animation())
        {
            if (Anim->ActiveAction != TEXT("Death")) Anim->PlayTemplateAction(TEXT("Death"), true);
            Anim->SetActionTime(FMath::Min(DeathPresentationElapsed, ClipLen));
            if (DeathPresentationElapsed >= Anim->ActiveDefinition.BlendSeconds) Anim->FinishPoseTransition();
        }
        M->TickAnimation(0.f, false);
        M->RefreshBoneTransforms();

        if (M->DoesSocketExist(TEXT("pelvis")))
        {
            const FTransform CurPelvis = M->GetSocketTransform(TEXT("pelvis"));
            if (bHavePrevDeathPelvis && DeltaSeconds > KINDA_SMALL_NUMBER)
            {
                RecordedDeathPelvisVel = (CurPelvis.GetLocation() - PrevDeathPelvisWorld.GetLocation()) / DeltaSeconds;
                FQuat DeltaQ = CurPelvis.GetRotation() * PrevDeathPelvisWorld.GetRotation().Inverse();
                DeltaQ.Normalize();
                if (DeltaQ.W < 0.f) DeltaQ = FQuat(-DeltaQ.X, -DeltaQ.Y, -DeltaQ.Z, -DeltaQ.W);
                FVector Axis;
                float Angle = 0.f;
                DeltaQ.ToAxisAndAngle(Axis, Angle);
                RecordedDeathPelvisAngVel = Axis * (Angle / DeltaSeconds);
            }
            PrevDeathPelvisWorld = CurPelvis;
            bHavePrevDeathPelvis = true;
        }

        if (DeathPresentationElapsed >= ForestWolfDeathRagdollLeadSeconds)
        {
            StartDeathRagdollLocal();
        }
        return;
    }

    // Fallback path (ragdoll budget full or CVar=0): play full authored 4-beat Death V2 clip then freeze at 0.00 ms
    if (bDeathRagdollFallback)
    {
        const float ClipLen = FMath::Max(0.1f, ClipLength(TEXT("Death")));
        if (auto* Anim = Animation())
        {
            Anim->SetActionTime(FMath::Min(DeathPresentationElapsed, ClipLen));
        }
        if (DeathPresentationElapsed >= ClipLen + 0.05f)
        {
            MonsterRagdollPhysics::GroundAnimatedPose(M);
            FreezeDeathRagdollLocal(false);
        }
        return;
    }

    // Phase 2: Active Scheme C V2 Chaos SLERP Muscle-Decay simulation
    DeathRagdollAge += DeltaSeconds;
    MonsterRagdollPhysics::LimitHandoffSpeed(M, DeathRagdollHandoff, DeltaSeconds);
    if (DeathMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::UpdateMuscleDecay(M, DeathMuscleDecay, DeltaSeconds);
    }

    DeathRagdollProbeAccum += DeltaSeconds;
    if (DeathRagdollProbeAccum < 0.10f) return;
    const float ProbeDt = DeathRagdollProbeAccum;
    DeathRagdollProbeAccum = 0.f;

    FHitResult Ground;
    FHitResult PelvisGround;
    const bool bAnySupport = MonsterRagdollPhysics::FindSupport(M, Ground);
    const bool bTorsoGrounded = MonsterRagdollPhysics::FindGround(M, TEXT("pelvis"), PelvisGround);
    const bool bGrounded = bAnySupport && bTorsoGrounded;
    const bool bSlow = MonsterRagdollPhysics::IsSettled(M, 10.f, 0.30f);
    DeathRagdollStableAge = (bGrounded && bSlow) ? (DeathRagdollStableAge + ProbeDt) : 0.f;

    if ((DeathRagdollAge >= 1.15f && DeathRagdollStableAge >= 0.40f) || DeathRagdollAge >= 7.0f)
    {
        FreezeDeathRagdollLocal(true);
    }
}

void AForestWolfMonster::FreezeDeathRagdollLocal(bool bFromPhysics)
{
    USkeletalMeshComponent* M = GetMesh();
    if (!M || bDeathRagdollFrozen) return;

    if (bFromPhysics)
    {
        MonsterRagdollPhysics::CapturePose(M, FrozenDeathPose);
    }
    else
    {
        M->SnapshotPose(FrozenDeathPose);
    }
    if (!FrozenDeathPose.bIsValid) return;

    if (bFromPhysics)
    {
        M->PutAllRigidBodiesToSleep();
        M->SetSimulatePhysics(false);
        M->SetAllBodiesSimulatePhysics(false);
        M->SetAllBodiesPhysicsBlendWeight(0.f);
    }

    M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
    M->bPauseAnims = false;
    M->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    M->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
    if (auto* PoseInst = Cast<UMonsterCorpsePoseAnimInstance>(M->GetAnimInstance()))
    {
        PoseInst->HoldPose(FrozenDeathPose);
    }
    M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    M->SetCollisionObjectType(ECC_Pawn);
    M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    MonsterRagdollPhysics::ForceEvaluatePose(M);

    DeathRagdollHandoff.FramesRemaining = 0;
    DeathMuscleDecay = FMonsterMuscleDecayState{};
    bDeathRagdollActive = false;
    bDeathRagdollFrozen = true;
    ReleaseDeathRagdollBudget();
    MonsterRagdollPhysics::RetireCorpseTicks(M);
    SetActorTickEnabled(false);
}

void AForestWolfMonster::OnPrepareMeleeAttack(APawn* Victim, float Distance2D)
{
    if (!HasAuthority()) return;
    const float CurSpeed = GetVelocity().Size2D();
    const bool bHasRunBite = AnimationSet && AnimationSet->FindAction(TEXT("AttackRunBite")) != nullptr;
    const bool bHasClaw    = AnimationSet && AnimationSet->FindAction(TEXT("AttackClaw")) != nullptr;

    // Balance Elden Ring melee rotation at +25% camera-safe spacing (255..322 cm):
    // open with airborne ER_DashCarveBite when charging at speed (never twice in a row),
    // then alternate ER_DoubleSnapBite (2-hit combo) and ER_RearSlamStrike (towering slam)!
    if (bHasRunBite && CurSpeed >= 260.f && Distance2D >= 275.f && ActiveMeleeVariant != 1)
    {
        ActiveMeleeVariant = 1; // ER_DashCarveBite (135 cm airborne torpedo streak down to camera-safe stand-off!)
    }
    else if (bHasClaw && (MeleeCycleCounter % 2 == 1))
    {
        ActiveMeleeVariant = 2; // ER_RearSlamStrike (towering direwolf double-paw earth slam, wide 165-deg cone!)
    }
    else
    {
        ActiveMeleeVariant = 0; // ER_DoubleSnapBite (2-hit carving snap-bite combo with mid-combo re-aim!)
    }
    ++MeleeCycleCounter;
    ForceNetUpdate();
}

float AForestWolfMonster::ActiveMeleeContactAngle() const
{
    // ER_RearSlamStrike (2) sweeps a wide 165-deg crushing cone; ER_DoubleSnapBite (0) sweeps 155-deg carving arc!
    if (ActiveMeleeVariant == 2) return 165.f;
    if (ActiveMeleeVariant == 0) return 155.f;
    return BiteContactAngle;
}

bool AForestWolfMonster::IsMeleeContactTimeAllowed(float SourceSeconds) const
{
    // ER_DoubleSnapBite (0) has 2 distinct live bite windows separated by the 0.56..0.70s cat-arch recoil!
    if (ActiveMeleeVariant == 0)
    {
        return (SourceSeconds >= 0.40f && SourceSeconds <= 0.56f)
            || (SourceSeconds >= 0.70f && SourceSeconds <= 0.88f);
    }
    return true;
}

bool AForestWolfMonster::ShouldResetComboContact(float PreviousSeconds, float CurrentSeconds) const
{
    // Re-arm damage & allow slight re-tracking right as ER_DoubleSnapBite transitions into Hit 2 (t=0.68s)!
    return ActiveMeleeVariant == 0 && PreviousSeconds < 0.68f && CurrentSeconds >= 0.68f;
}

float AForestWolfMonster::ActiveMeleeDamageScale() const
{
    if (ActiveMeleeVariant == 2) return 1.25f; // ER_RearSlamStrike heavy towering double-paw crush!
    if (ActiveMeleeVariant == 0)
    {
        // ER_DoubleSnapBite two-beat combo: Hit 1 = 0.65x carving bite, Hit 2 = 0.85x finisher chomp!
        return (StateSeconds >= 0.66f) ? 0.85f : 0.65f;
    }
    return 1.0f; // ER_DashCarveBite
}

float AForestWolfMonster::MeleeMinStandOff(const APawn* Victim) const
{
    float TargetR = 34.f, TargetHH = 88.f;
    if (IsValid(Victim))
    {
        MonsterTargeting::ContactBody(Victim)->GetSimpleCollisionCylinder(TargetR, TargetHH);
    }
    const float SelfR = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
    return SelfR + TargetR + FMath::Max(20.f, MeleeCameraClearance);
}

void AForestWolfMonster::AdvanceMeleeLunge(float PreviousSeconds, float CurrentSeconds)
{
    if (!HasAuthority() || State != EWolfState::Bite || CurrentSeconds <= PreviousSeconds) return;
    UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Move || !Move->IsMovingOnGround()) return;

    const FVector Dir = ActiveAttackDirection().GetSafeNormal2D();
    if (Dir.IsNearlyZero()) return;

    // 1) Anticipation micro-coil backstep (0.00..0.34s of DoubleSnapBite / RearSlam): if the player shoved right into
    //    the wolf's snout before the attack began, gently ease back along the authored crouch/rear coil so the wolf
    //    frames cleanly outside the first-person camera lens before unleashing its strike!
    APawn* Victim = ActiveAttackTarget();
    if (IsValid(Victim) && ActiveMeleeVariant != 1 && CurrentSeconds <= 0.34f)
    {
        const float MinStandOff = MeleeMinStandOff(Victim);
        const FVector ToVictim = MonsterTargeting::ContactBody(Victim)->GetActorLocation() - GetActorLocation();
        const float ProjDist = FVector::DotProduct(FVector(ToVictim.X, ToVictim.Y, 0.f), Dir);
        const float Deficit = (MinStandOff - 10.f) - ProjDist;
        if (Deficit > 2.f)
        {
            const float Dt = FMath::Max(0.f, CurrentSeconds - PreviousSeconds);
            const float BackStep = FMath::Min(Deficit, 185.f * Dt);
            if (BackStep > 0.1f)
            {
                const FVector BackDelta = -Dir * BackStep;
                FHitResult FloorCheck;
                const FVector ProbeStart = GetActorLocation() + BackDelta + FVector(0.f, 0.f, 35.f);
                FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(ForestWolfCoilBack), false, this);
                FloorParams.AddIgnoredActor(Victim);
                FCollisionObjectQueryParams FloorObjs;
                FloorObjs.AddObjectTypesToQuery(ECC_WorldStatic);
                FloorObjs.AddObjectTypesToQuery(ECC_WorldDynamic);
                const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 60.f;
                if (GetWorld()->LineTraceSingleByObjectType(FloorCheck, ProbeStart, ProbeStart - FVector(0.f, 0.f, HalfH + 70.f), FloorObjs, FloorParams)
                    && Move->IsWalkable(FloorCheck))
                {
                    FHitResult BackHit;
                    Move->SafeMoveUpdatedComponent(BackDelta, GetActorQuat(), true, BackHit);
                    Move->bForceNextFloorCheck = true;
                }
            }
        }
    }

    // 2) Non-linear smoothstep lunge momentum matched to each Elden Ring combat kit strike window:
    //   - ER_DashCarveBite  (1): 135 cm airborne torpedo dash across 0.10..0.40s
    //   - ER_RearSlamStrike (2):  55 cm towering crash plunge across 0.42..0.60s
    //   - ER_DoubleSnapBite (0): TWO-BEAT lunge — Hit 1 (+44 cm @ 0.36..0.52s) + Hit 2 (+52 cm @ 0.66..0.82s)!
    auto EvalLungeDelta = [&](float StartT, float EndT, float TotalDist) -> float
    {
        const float A0 = FMath::Clamp((PreviousSeconds - StartT) / FMath::Max(0.01f, EndT - StartT), 0.f, 1.f);
        const float A1 = FMath::Clamp((CurrentSeconds  - StartT) / FMath::Max(0.01f, EndT - StartT), 0.f, 1.f);
        const float S0 = A0 * A0 * (3.f - 2.f * A0);
        const float S1 = A1 * A1 * (3.f - 2.f * A1);
        return TotalDist * (S1 - S0);
    };

    float DeltaDist = 0.f;
    if (ActiveMeleeVariant == 1)
    {
        DeltaDist = EvalLungeDelta(0.10f, 0.40f, 135.f);
    }
    else if (ActiveMeleeVariant == 2)
    {
        DeltaDist = EvalLungeDelta(0.42f, 0.60f, 55.f);
    }
    else
    {
        DeltaDist = EvalLungeDelta(0.36f, 0.52f, 44.f) + EvalLungeDelta(0.66f, 0.82f, 52.f);
    }
    if (DeltaDist <= 0.05f) return;

    // Enforce camera-safe minimum stand-off (~194-202 cm center-to-center) so jaws & claws slash cleanly in front
    // of the player's eyes without EVER piercing the first-person camera!
    if (IsValid(Victim))
    {
        const float StandOff = MeleeMinStandOff(Victim);
        const FVector ToVictim = MonsterTargeting::ContactBody(Victim)->GetActorLocation() - GetActorLocation();
        const float ProjDist = FVector::DotProduct(FVector(ToVictim.X, ToVictim.Y, 0.f), Dir);
        if (ProjDist > 0.f)
        {
            const float Allowed = FMath::Max(0.f, ProjDist - StandOff);
            DeltaDist = FMath::Min(DeltaDist, Allowed);
        }
    }
    if (DeltaDist <= 0.05f) return;

    FHitResult Hit;
    const FVector MoveDelta = Dir * DeltaDist;
    Move->SafeMoveUpdatedComponent(MoveDelta, GetActorQuat(), true, Hit);
    if (Hit.bBlockingHit && Hit.Time < 0.99f)
    {
        FVector SlideDelta = FVector::VectorPlaneProject(MoveDelta * (1.f - Hit.Time), Hit.Normal);
        SlideDelta.Z = 0.f;
        if (SlideDelta.SizeSquared2D() > 0.25f)
        {
            FHitResult SlideHit;
            Move->SafeMoveUpdatedComponent(SlideDelta, GetActorQuat(), true, SlideHit);
        }
    }
    Move->bForceNextFloorCheck = true;
}

void AForestWolfMonster::OnAttackLanded(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim)) return;
    if (CombatControl::IsImmune(Victim) || Victim->ActorHasTag(TEXT("KnockbackImmune"))) return;
    if (UHorseRiderComponent::IsRiding(Victim) || UPlayerKnockdownComponent::IsKnockedDownOrPending(Victim)) return;

    // Weighted visceral impact pushback matched to each wolf attack's kinetic force:
    const FVector Dir = (State == EWolfState::Pounce && !ActiveAttackDirection().IsNearlyZero())
        ? ActiveAttackDirection().GetSafeNormal2D()
        : (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
    if (Dir.IsNearlyZero()) return;
    float PushSpeed = 160.f, LiftSpeed = 40.f, EstDistCm = 75.f;
    if (State == EWolfState::Pounce)       { PushSpeed = 360.f; LiftSpeed = 120.f; EstDistCm = 140.f; }
    else if (ActiveMeleeVariant == 2)      { PushSpeed = 310.f; LiftSpeed =  90.f; EstDistCm = 115.f; } // ER_RearSlamStrike crushing slam!
    else if (ActiveMeleeVariant == 1)      { PushSpeed = 250.f; LiftSpeed =  60.f; EstDistCm =  95.f; } // ER_DashCarveBite torpedo dash!
    else if (StateSeconds >= 0.66f)        { PushSpeed = 260.f; LiftSpeed =  65.f; EstDistCm =  98.f; } // ER_DoubleSnapBite Hit 2 finisher!

    if (UMonsterCombatComponent* VictimCombat = Victim->FindComponentByClass<UMonsterCombatComponent>())
    {
        VictimCombat->ReceiveDirectedKnockback(this, Dir, EstDistCm);
        return;
    }
    ACharacter* HitChar = Cast<ACharacter>(Victim);
    if (!HitChar || !HitChar->GetCharacterMovement()) return;
    HitChar->LaunchCharacter(Dir * PushSpeed + FVector(0.f, 0.f, LiftSpeed), false, false);
    if (UFPSPlayerBodyComponent* Body = HitChar->FindComponentByClass<UFPSPlayerBodyComponent>())
    {
        Body->RecordKnockback(Dir, EstDistCm, 0.18f);
    }
}

float AForestWolfMonster::CombatStoppingRange() const
{
    // First-person readable melee stop range: 255 cm center-to-center (+25%, strictly inside 280+34=314 cm trigger,
    // keeping snout ~173 cm clear of player camera so attacks & telegraphs read cleanly without face-clipping!).
    return FMath::Max(205.f, BiteTriggerRange - 25.f);
}

bool AForestWolfMonster::MaintainCombatSpacing(const APawn* Victim, float DeltaSeconds)
{
    if (!HasAuthority() || !IsValid(Victim) || Dead() || Busy() || DeltaSeconds <= KINDA_SMALL_NUMBER) return false;
    UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Move || !Move->IsMovingOnGround()) return false;

    const FVector VictimLoc = MonsterTargeting::ContactBody(Victim)->GetActorLocation();
    const FVector Away = (GetActorLocation() - VictimLoc).GetSafeNormal2D();
    if (Away.IsNearlyZero()) return false;

    const float Dist2D = FVector::Dist2D(GetActorLocation(), VictimLoc);
    const float DesiredMin = MeleeMinStandOff(Victim) - 14.f; // ~180-188 cm crowd threshold (+25% spacing)
    if (Dist2D >= DesiredMin) return false;

    const float Step = FMath::Min(DesiredMin + 14.f - Dist2D, 165.f * DeltaSeconds);
    if (Step <= 0.1f) return false;

    const FVector Delta = Away * Step;
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 60.f;
    FHitResult Floor;
    FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(ForestWolfSpacingFloor), false, this);
    FloorParams.AddIgnoredActor(Victim);
    const FVector Probe = GetActorLocation() + Delta + FVector(0.f, 0.f, 35.f);
    FCollisionObjectQueryParams FloorObjs;
    FloorObjs.AddObjectTypesToQuery(ECC_WorldStatic);
    FloorObjs.AddObjectTypesToQuery(ECC_WorldDynamic);
    if (!GetWorld()->LineTraceSingleByObjectType(Floor, Probe, Probe - FVector(0.f, 0.f, HalfH + 70.f), FloorObjs, FloorParams)
        || !Move->IsWalkable(Floor))
    {
        return false; // Back against cliff/ledge — hold cleanly instead of stepping off!
    }

    FHitResult MoveHit;
    Move->SafeMoveUpdatedComponent(Delta, GetActorQuat(), true, MoveHit);
    if (MoveHit.bBlockingHit && MoveHit.Time < 0.08f) return false; // Back against solid wall — hold cleanly!
    Move->bForceNextFloorCheck = true;
    return true;
}

void AForestWolfMonster::FaceCombatTarget(const APawn* Victim, float DeltaSeconds, float TurnRateDeg)
{
    if (!HasAuthority() || !IsValid(Victim) || Dead() || Busy()) return;
    const FVector ToTarget = Victim->GetActorLocation() - GetActorLocation();
    if (ToTarget.SizeSquared2D() < 16.f) return;
    const float DesiredYaw = ToTarget.Rotation().Yaw;
    const float NextYaw = FMath::FixedTurn(GetActorRotation().Yaw, DesiredYaw, FMath::Max(60.f, TurnRateDeg) * FMath::Max(0.f, DeltaSeconds));
    SetActorRotation(FRotator(0.f, NextYaw, 0.f));
}

bool AForestWolfMonster::CanAttack(APawn* Victim) const
{
    if (!IsValid(Victim)) return false;
    // Skip encounter Howl if target is already within close ambush distance (< 480 cm) so wolf attacks immediately without pausing!
    const bool bSavedHowl = bHowlOnEncounter;
    if (bSavedHowl && !HasAlerted() && FVector::Dist2D(GetActorLocation(), Victim->GetActorLocation()) < 480.f)
    {
        const_cast<AForestWolfMonster*>(this)->bHowlOnEncounter = false;
        const bool bResult = Super::CanAttack(Victim);
        const_cast<AForestWolfMonster*>(this)->bHowlOnEncounter = bSavedHowl;
        return bResult;
    }
    return Super::CanAttack(Victim);
}

bool AForestWolfMonster::StartAttack(APawn* Victim)
{
    if (!IsValid(Victim)) return false;
    if (bHowlOnEncounter && !HasAlerted() && FVector::Dist2D(GetActorLocation(), Victim->GetActorLocation()) < 480.f)
    {
        MarkAlerted();
    }
    return Super::StartAttack(Victim);
}

bool AForestWolfMonster::BuildHuntingPounce(APawn* Victim, FVector& Landing) const
{
    if (!IsValid(Victim) || !HuntingSightFrom(Victim, GetActorLocation())) return false;
    const FVector Start = GetActorLocation();
    const FVector Position = MonsterTargeting::ContactBody(Victim)->GetActorLocation();
    const float Distance = FVector::Dist2D(Start, Position);
    const float Duration = PounceTravelEnd - PounceTravelStart;
    if (Distance < PounceMinRange || Distance > PounceMaxRange || Duration <= SMALL_NUMBER) return false;

    const UCapsuleComponent* Capsule = GetCapsuleComponent();
    const UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Capsule || !Move) return false;
    const float SelfR = Capsule->GetScaledCapsuleRadius();
    const float HalfH = Capsule->GetScaledCapsuleHalfHeight();
    float TargetR = 34.f, TargetHH = 88.f;
    MonsterTargeting::ContactBody(Victim)->GetSimpleCollisionCylinder(TargetR, TargetHH);

    const FVector Lead = PredictHuntingTarget(
        Victim, Duration * FMath::Clamp(PounceLeadStrength, 0.f, 1.5f), PounceMaxLeadDistance) - Position;

    // Hard-surface-only sweep: IGNORE ECC_Pawn so the wolf arcs cleanly OVER/THROUGH the target,
    // while strictly BLOCKING all WorldStatic / WorldDynamic / PhysicsBody / Destructible walls, ceilings & floors!
    FCollisionResponseContainer HardOnly = Capsule->GetCollisionResponseToChannels();
    HardOnly.SetResponse(ECC_Pawn, ECR_Ignore);
    const FCollisionResponseParams HardResponse(HardOnly);
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(SelfR, FMath::Max(SelfR, HalfH - 1.f));
    FCollisionQueryParams Params(SCENE_QUERY_STAT(ForestWolfPassThroughPounce), false, this);
    Params.AddIgnoredActor(Victim);
    Params.AddIgnoredActor(MonsterTargeting::ContactBody(Victim));

    const float MinBehindClearance = SelfR + TargetR + 38.f; // >= ~106 cm behind target so landing clears victim capsule!
    const float PrimaryOver = FMath::Max(MinBehindClearance, PounceOvershootDistance);
    const float FrontFallback = FMath::Max(PounceStandOff, SelfR + TargetR + 70.f);
    // Priority: overshoot behind target (full unobstructed arc!) -> shorter behind -> front fallback when target's back is against a wall!
    const float SignedOffsets[] = { +PrimaryOver, +FMath::Max(MinBehindClearance, PrimaryOver * 0.78f), +MinBehindClearance, -FrontFallback };
    const float TryHeights[]    = { PounceArcHeight, 62.f, 34.f };
    const int32 LeadCandidates  = Lead.IsNearlyZero(1.f) ? 1 : 3;
    const float MaxFlightDist   = PounceMaxRange + PrimaryOver + 60.f;

    for (const float TryHeight : TryHeights)
    {
        if (TryHeight > PounceArcHeight + 0.1f) continue;
        for (const float OffsetAlongDir : SignedOffsets)
        {
            for (int32 Cand = 0; Cand < LeadCandidates; ++Cand)
            {
                const FVector Aim = Position + Lead * (1.f - 0.5f * Cand);
                const FVector Dir = (Aim - Start).GetSafeNormal2D();
                if (Dir.IsNearlyZero()) continue;

                FVector End = Aim + Dir * OffsetAlongDir;
                FVector Travel(End.X - Start.X, End.Y - Start.Y, 0.f);
                if (Travel.Size2D() < 120.f || Travel.Size2D() > MaxFlightDist) continue;

                // Verify walkable hard floor at landing (ignoring Pawns so another character never fakes a floor!)
                End.Z = Victim->GetNavAgentLocation().Z;
                FHitResult Floor;
                FCollisionObjectQueryParams FloorObjs;
                FloorObjs.AddObjectTypesToQuery(ECC_WorldStatic);
                FloorObjs.AddObjectTypesToQuery(ECC_WorldDynamic);
                if (!GetWorld()->LineTraceSingleByObjectType(Floor, End + FVector(0.f, 0.f, 110.f),
                    End - FVector(0.f, 0.f, 175.f), FloorObjs, Params) || !Move->IsWalkable(Floor))
                {
                    continue;
                }
                End = Floor.ImpactPoint + FVector(0.f, 0.f, HalfH + 2.f);
                if (FMath::Abs(End.Z - Start.Z) > HuntingHeightTolerance ||
                    FMath::Abs(Floor.ImpactPoint.Z - Victim->GetNavAgentLocation().Z) > HuntingHeightTolerance)
                {
                    continue;
                }

                // Landing capsule must be 100% clear of any hard wall/prop geometry!
                if (GetWorld()->OverlapBlockingTestByChannel(End, FQuat::Identity,
                    Capsule->GetCollisionObjectType(), Shape, Params, HardResponse))
                {
                    continue;
                }

                // 16-segment continuous parabolic hard-surface sweep (zero wall/pillar/ceiling clipping!)
                bool bClear = true;
                FVector Prev = Start;
                for (int32 Step = 1; Step <= 16; ++Step)
                {
                    const float Alpha = Step / 16.f;
                    const FVector Next = FMath::Lerp(Start, End, Alpha) + FVector(0.f, 0.f, FMath::Sin(Alpha * PI) * TryHeight);
                    FHitResult SweepHit;
                    if (GetWorld()->SweepSingleByChannel(SweepHit, Prev, Next, FQuat::Identity,
                        Capsule->GetCollisionObjectType(), Shape, Params, HardResponse))
                    {
                        bClear = false;
                        break;
                    }
                    Prev = Next;
                }
                if (!bClear) continue;

                const_cast<AForestWolfMonster*>(this)->ActivePounceArcHeight = TryHeight;
                Landing = End;
                return true;
            }
        }
    }
    return false;
}

bool AForestWolfMonster::HuntingContact(const APawn* Victim, bool bPounce) const
{
    if (!bPounce)
    {
        return Super::HuntingContact(Victim, false);
    }
    if (!IsValid(Victim)) return false;
    if (const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>())
    {
        if (Vitals->IsDead()) return false;
    }
    if (!HuntingSightFrom(Victim, GetActorLocation())) return false;

    const AActor* TargetBody = MonsterTargeting::ContactBody(Victim);
    float TargetR = 34.f, TargetHH = 88.f;
    TargetBody->GetSimpleCollisionCylinder(TargetR, TargetHH);
    const float SelfR = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 60.f;

    // Allow generous vertical envelope while soaring over the target along the 98 cm parabolic arc!
    const float FeetZ = GetActorLocation().Z - HalfH;
    if (FMath::Abs(Victim->GetNavAgentLocation().Z - FeetZ) > HuntingHeightTolerance + 45.f) return false;

    const FVector Offset = TargetBody->GetActorLocation() - GetActorLocation();
    const FVector Planar(Offset.X, Offset.Y, 0.f);
    const float Dist2D = Planar.Size2D();
    const float MaxReach = PounceContactReach + TargetR;
    if (Dist2D > MaxReach) return false;

    // Direct overhead/pass-through body sweep always registers cleanly even right as center crosses target!
    if (Dist2D <= SelfR + TargetR + 55.f) return true;

    const float HalfAngle = FMath::Clamp(PounceContactAngle, 1.f, 180.f) * 0.5f;
    const FVector Forward = ActiveAttackDirection().GetSafeNormal2D();
    if (Planar.IsNearlyZero(1.f) || FVector::DotProduct(Forward, Planar.GetSafeNormal()) >= FMath::Cos(FMath::DegreesToRadians(HalfAngle)))
    {
        return true;
    }
    for (float Angle : { -HalfAngle, HalfAngle })
    {
        if (FMath::PointDistToSegmentSquared(Planar, FVector::ZeroVector,
            Forward.RotateAngleAxis(Angle, FVector::UpVector) * MaxReach) <= FMath::Square(TargetR))
        {
            return true;
        }
    }
    return false;
}

FVector AForestWolfMonster::PouncePathPoint(const FVector& Start, const FVector& End, float Alpha) const
{
    const float Height = ActivePounceArcHeight > 1.f ? ActivePounceArcHeight : PounceArcHeight;
    return FMath::Lerp(Start, End, Alpha) + FVector(0.f, 0.f, FMath::Sin(Alpha * PI) * Height);
}

float AForestWolfMonster::PounceFlightDuration(const FVector& Start, const FVector& End) const
{
    // Scale flight duration smoothly with overshoot distance (~920 cm/s soaring speed, clamped 0.44..0.72s)
    // so long behind-target leaps keep natural athletic hang-time & stay synced with airborne animation!
    const float Dist2D = FVector::Dist2D(Start, End);
    return FMath::Clamp(Dist2D / 920.f, 0.44f, 0.72f);
}

void AForestWolfMonster::OnPounceFlightStarted()
{
    if (!HasAuthority()) return;
    bPendingRestorePouncePawnCollision = false;
    PounceRestoreWaitSeconds = 0.f;
    SetPouncePassThrough(true);
}

void AForestWolfMonster::FinishPounceMovement()
{
    Super::FinishPounceMovement();
    if (!HasAuthority() || !bPouncePassThroughActive) return;

    if (!IsOverlappingOtherPawn())
    {
        bPendingRestorePouncePawnCollision = false;
        PounceRestoreWaitSeconds = 0.f;
        SetPouncePassThrough(false);
    }
    else
    {
        // Defer restoring Pawn block until wolf & player capsules separate (prevents welding/physics launch!)
        bPendingRestorePouncePawnCollision = true;
        PounceRestoreWaitSeconds = 0.f;
    }
}

void AForestWolfMonster::SetPouncePassThrough(bool bEnable)
{
    if (bPouncePassThroughActive == bEnable) return;
    bPouncePassThroughActive = bEnable;
    ApplyPouncePassThroughCollision(bEnable);
    if (HasAuthority())
    {
        ForceNetUpdate();
    }
}

void AForestWolfMonster::ApplyPouncePassThroughCollision(bool bEnable)
{
    // Route through unified reference-counted FPawnPassthroughLease (strictly toggles ONLY ECC_Pawn,
    // preserves all WorldStatic/WorldDynamic/PhysicsBody/Destructible walls, and excludes soaring wolf from 1P camera retract).
    if (UEntityContactSubsystem* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
    {
        if (bEnable)
        {
            ContactSub->AcquirePassthroughLease(this, TEXT("WolfPounce"), 1.6f, /*bIgnoreAllPawns=*/true);
        }
        else
        {
            ContactSub->ReleasePassthroughLease(this, TEXT("WolfPounce"));
        }
        return;
    }
    if (UCapsuleComponent* Capsule = GetCapsuleComponent())
    {
        // Preview/fallback world without GameWorld subsystem:
        Capsule->SetCollisionResponseToChannel(ECC_Pawn, bEnable ? ECR_Ignore : SavedPouncePawnResponse);
    }
}

void AForestWolfMonster::OnRep_ActiveMeleeVariant()
{
    if (!HasAuthority() && State == EWolfState::Bite && StateSeconds >= BiteWindup)
    {
        if (auto* Anim = Animation())
        {
            const FName Desired = ResolveMeleeActionName();
            if (Anim->ActiveAction != Desired)
            {
                Anim->PlayTemplateAction(Desired, true);
            }
        }
    }
}

void AForestWolfMonster::OnRep_PouncePassThrough()
{
    ApplyPouncePassThroughCollision(bPouncePassThroughActive);
}

bool AForestWolfMonster::IsOverlappingOtherPawn() const
{
    const UCapsuleComponent* Capsule = GetCapsuleComponent();
    if (!Capsule || !GetWorld()) return false;
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(
        Capsule->GetScaledCapsuleRadius() + 2.f,
        FMath::Max(Capsule->GetScaledCapsuleRadius(), Capsule->GetScaledCapsuleHalfHeight() - 2.f));
    FCollisionQueryParams Params(SCENE_QUERY_STAT(ForestWolfPounceRestore), false, this);
    return GetWorld()->OverlapAnyTestByChannel(GetActorLocation(), GetActorQuat(), ECC_Pawn, Shape, Params);
}

void AForestWolfMonster::TickPendingPounceCollisionRestore(float DeltaSeconds)
{
    if (!HasAuthority() || !bPendingRestorePouncePawnCollision) return;
    if (Dead())
    {
        bPendingRestorePouncePawnCollision = false;
        bPouncePassThroughActive = false;
        return;
    }
    PounceRestoreWaitSeconds += FMath::Max(0.f, DeltaSeconds);
    if (!IsOverlappingOtherPawn())
    {
        bPendingRestorePouncePawnCollision = false;
        SetPouncePassThrough(false);
        return;
    }
    // Gentle horizontal nudge along pounce direction if player backpedaled into exact landing spot:
    if (PounceRestoreWaitSeconds >= 0.05f)
    {
        if (UCharacterMovementComponent* Move = GetCharacterMovement(); Move && Move->IsMovingOnGround())
        {
            const FVector NudgeDir = !ActiveAttackDirection().IsNearlyZero()
                ? ActiveAttackDirection().GetSafeNormal2D() : GetActorForwardVector().GetSafeNormal2D();
            FHitResult Hit;
            Move->SafeMoveUpdatedComponent(NudgeDir * (140.f * DeltaSeconds), GetActorQuat(), true, Hit);
        }
    }
    if (PounceRestoreWaitSeconds >= 0.65f)
    {
        bPendingRestorePouncePawnCollision = false;
        SetPouncePassThrough(false);
    }
}

FName AForestWolfMonster::ResolveMeleeActionName() const
{
    if (ActiveMeleeVariant == 1 && AnimationSet && AnimationSet->FindAction(TEXT("AttackRunBite")))
    {
        return TEXT("AttackRunBite");
    }
    if (ActiveMeleeVariant == 2 && AnimationSet && AnimationSet->FindAction(TEXT("AttackClaw")))
    {
        return TEXT("AttackClaw");
    }
    return TEXT("AttackBite");
}

bool AForestWolfMonster::ShouldPlayStunLoop() const
{
    if (!AnimationSet || !AnimationSet->FindAction(TEXT("StunLoop"))) return false;
    if (Combat && (Combat->bStunned || Combat->StunSecondsRemaining() > 0.f)) return true;
    return ReactionSeconds >= 0.90f;
}

void AForestWolfMonster::StartHitPresentation()
{
    if (ShouldPlayStunLoop())
    {
        ReactionAction = TEXT("StunLoop");
        if (auto* Anim = Animation())
        {
            Anim->PlayTemplateAction(TEXT("StunLoop"), true);
        }
        return;
    }
    Super::StartHitPresentation();
}

void AForestWolfMonster::SetHitPresentationTime(float Elapsed, float Remaining)
{
    if (ReactionAction == TEXT("StunLoop"))
    {
        const float LoopLen = ClipLength(TEXT("StunLoop"));
        if (auto* Anim = Animation())
        {
            if (Anim->ActiveAction != TEXT("StunLoop"))
            {
                Anim->PlayTemplateAction(TEXT("StunLoop"), true);
            }
            const float T = LoopLen > SMALL_NUMBER ? FMath::Fmod(FMath::Max(0.f, Elapsed), LoopLen) : 0.f;
            Anim->SetActionTime(T);
        }
        return;
    }
    Super::SetHitPresentationTime(Elapsed, Remaining);
}

void AForestWolfMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    auto AddPath = [&Out](const TCHAR* PathStr)
    {
        FSoftObjectPath Path(PathStr);
        if (Path.IsValid()) Out.AddUnique(MoveTemp(Path));
    };
    AddPath(ForestWolfAnimSetPath);
    if (bIncludeVisuals)
    {
        AddPath(ForestWolfMeshPath);
        AddPath(ForestWolfSoftCorpseDataPath);
        AddPath(ForestWolfSoftCorpseMeshPath);
        for (const TCHAR* AnimPath : ForestWolfAnimPaths)
        {
            AddPath(AnimPath);
        }
    }
}

bool AForestWolfMonster::PrepareForestWolfPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
    if (!InMesh || !InMesh->GetPathName().StartsWith(TEXT("/Game/Monsters/ForestWolf/"))) return false;
    UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
    if (!Asset || !Asset->GetPathName().StartsWith(TEXT("/Game/Monsters/ForestWolf/"))) return false;
    InMesh->SetEnablePerPolyCollision(false);

    const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
    TArray<FTransform> Frames = Ref.GetRefBonePose();
    for (int32 I = 0; I < Frames.Num(); ++I)
    {
        if (Ref.GetParentIndex(I) >= 0)
        {
            Frames[I] *= Frames[Ref.GetParentIndex(I)];
        }
    }

    auto BonePos = [&](const TCHAR* Name) -> FVector
    {
        const int32 Idx = Ref.FindBoneIndex(Name);
        return Idx != INDEX_NONE ? Frames[Idx].GetLocation() : FVector::ZeroVector;
    };

    // Derive exact component-space anatomical canine basis directly from SK_ForestWolf RefSkeleton!
    const FVector Upright = FVector::UpVector;
    FVector Forward = (BonePos(TEXT("chest")) - BonePos(TEXT("pelvis"))).GetSafeNormal2D();
    if (Forward.IsNearlyZero()) Forward = FVector(0.f, 1.f, 0.f);
    FVector LeftDir = (BonePos(TEXT("upperarm_l")) - BonePos(TEXT("upperarm_r"))).GetSafeNormal2D();
    if (LeftDir.IsNearlyZero()) LeftDir = FVector::CrossProduct(Upright, Forward).GetSafeNormal();

    struct FBodySpec { const TCHAR* Bone; const TCHAR* End; float Radius; float ExtraLen; float Mass; };
    // 24 anatomical canine capsules (+ 1 NoCollision root container = 25 total), calibrated to measured SK_ForestWolf lateral skin half-widths!
    static const FBodySpec Specs[] = {
        // Axial core calibrated to actual timber-wolf flank/ruff/cheek widths (flush fur seating, zero hover & zero clipping!)
        { TEXT("pelvis"),     TEXT("spine_01"),    14.2f,  0.f, 9.0f },
        { TEXT("spine_01"),   TEXT("spine_02"),    13.5f,  0.f, 7.0f },
        { TEXT("spine_02"),   TEXT("spine_03"),    14.4f,  0.f, 7.5f },
        { TEXT("spine_03"),   TEXT("chest"),       14.8f,  0.f, 8.5f },
        { TEXT("chest"),      TEXT("neck_01"),     15.0f,  0.f, 8.0f },
        { TEXT("neck_01"),    TEXT("neck_02"),     10.4f,  0.f, 2.8f },
        { TEXT("neck_02"),    TEXT("head"),         9.6f,  0.f, 2.6f },
        { TEXT("head"),       TEXT("jaw"),          8.6f, 14.f, 4.4f },
        // 4 Canine Legs — full 3-segment articulation (upperarm/forearm/hand & thigh/calf/hock)
        { TEXT("upperarm_l"), TEXT("forearm_l"),    6.0f,  0.f, 2.4f },
        { TEXT("forearm_l"),  TEXT("hand_l"),       4.4f,  0.f, 1.6f },
        { TEXT("hand_l"),     TEXT("front_toe_l"),  3.8f,  4.f, 1.0f },
        { TEXT("upperarm_r"), TEXT("forearm_r"),    6.0f,  0.f, 2.4f },
        { TEXT("forearm_r"),  TEXT("hand_r"),       4.4f,  0.f, 1.6f },
        { TEXT("hand_r"),     TEXT("front_toe_r"),  3.8f,  4.f, 1.0f },
        { TEXT("thigh_l"),    TEXT("calf_l"),       7.2f,  0.f, 3.2f },
        { TEXT("calf_l"),     TEXT("hock_l"),       4.8f,  0.f, 1.8f },
        { TEXT("hock_l"),     TEXT("rear_toe_l"),   3.8f,  4.f, 1.0f },
        { TEXT("thigh_r"),    TEXT("calf_r"),       7.2f,  0.f, 3.2f },
        { TEXT("calf_r"),     TEXT("hock_r"),       4.8f,  0.f, 1.8f },
        { TEXT("hock_r"),     TEXT("rear_toe_r"),   3.8f,  4.f, 1.0f },
        // 4-segment bushy wolf tail calibrated to real fur thickness for flush ground flop!
        { TEXT("tail_01"),    TEXT("tail_02"),      5.2f,  0.f, 0.8f },
        { TEXT("tail_02"),    TEXT("tail_03"),      4.8f,  0.f, 0.7f },
        { TEXT("tail_03"),    TEXT("tail_04"),      4.4f,  0.f, 0.6f },
        { TEXT("tail_04"),    nullptr,              3.8f, 10.f, 0.5f },
    };

    struct FRefCap { FVector Center; FVector HalfAxis; double Radius; };
    TArray<FRefCap> RefCaps;

    Asset->Modify();
    Asset->SkeletalBodySetups.Reset();
    Asset->ConstraintSetup.Reset();
    Asset->CollisionDisableTable.Reset();

    // 1) Tiny NoCollision `root` container body (required by AlignContainerRoot during Scheme C ragdoll handoff)
    const int32 RootIdx = Ref.FindBoneIndex(TEXT("root"));
    if (RootIdx != INDEX_NONE)
    {
        USkeletalBodySetup* RootBody = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        RootBody->BoneName = TEXT("root");
        RootBody->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        RootBody->PhysicsType = PhysType_Default;
        RootBody->bConsiderForBounds = false;
        FKSphereElem Sphere;
        Sphere.Radius = 1.0f;
        RootBody->AggGeom.SphereElems.Add(Sphere);
        RootBody->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        RootBody->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        RootBody->DefaultInstance.SetMassOverride(1.0f);
        RootBody->InvalidatePhysicsData();
        RootBody->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(RootBody);
        RefCaps.Add({ Frames[RootIdx].GetLocation(), FVector::ZeroVector, 1.0 });
    }

    // 2) Create 24 anatomical capsules covering spine, head, 4x 3-segment legs, and 4-segment tail
    for (const auto& S : Specs)
    {
        const int32 BI = Ref.FindBoneIndex(S.Bone);
        if (BI < 0) continue;
        const FTransform& Frame = Frames[BI];
        const FVector Start = Frame.GetLocation();
        FVector End = Start;
        FVector Axis = -Forward;
        if (S.End)
        {
            const int32 EI = Ref.FindBoneIndex(S.End);
            if (EI < 0) continue;
            End = Frames[EI].GetLocation();
            Axis = (End - Start).GetSafeNormal(UE_SMALL_NUMBER, Forward);
            if (FString(S.Bone) == TEXT("head")) Axis = Forward;
        }
        else
        {
            // tail_04 tip extends backward-down along tail_03 -> tail_04 direction
            const int32 ParentBoneIdx = Ref.GetParentIndex(BI);
            Axis = (ParentBoneIdx >= 0) ? (Start - Frames[ParentBoneIdx].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, -Forward) : -Forward;
        }
        if (S.ExtraLen > 0.f) End += Axis * S.ExtraLen;
        const double Scale = FMath::Max(1e-4, Frame.GetScale3D().GetAbsMax());
        const double SegLen = FVector::Distance(Start, End);
        const double CylLen = FMath::Max(0.0, SegLen - 1.15 * S.Radius);
        const FVector Center = (Start + End) * 0.5;

        USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = S.Bone;
        Body->PhysicsType = PhysType_Default;

        FKSphylElem Shape;
        Shape.Center = Frame.InverseTransformPosition(Center);
        Shape.Rotation = FRotationMatrix::MakeFromZ(Frame.InverseTransformVectorNoScale(Axis)).Rotator();
        Shape.Radius = float(S.Radius / Scale);
        Shape.Length = float(CylLen / Scale);
        Body->AggGeom.SphylElems.Add(Shape);
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Body->DefaultInstance.SetMassOverride(S.Mass);
        Body->DefaultInstance.bUseCCD = true;
        Body->DefaultInstance.LinearDamping = 0.35f;
        Body->DefaultInstance.AngularDamping = 1.45f;
        Body->DefaultInstance.SetPositionSolverIterationCount(20);
        Body->DefaultInstance.SetVelocitySolverIterationCount(10);
        Body->DefaultInstance.SetMaxDepenetrationVelocity(62.f);
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
        RefCaps.Add({ Center, Axis * (CylLen * 0.5), double(S.Radius) });
    }
    Asset->UpdateBodySetupIndexMap();

    // 3) Author 24 strict single-sided anatomical canine PhysicsConstraints (+X=Shaft, +Y=Flexion -> Swing1 around +Z!)
    struct FQuadJointLim { float Swing1; float Swing2; float Twist; float HingeOffset; };
    auto LimitsFor = [](const FString& S) -> FQuadJointLim
    {
        if (S.StartsWith(TEXT("spine_")) || S == TEXT("chest")) return { 12.f, 15.f, 10.f,  0.f };
        if (S.StartsWith(TEXT("neck_")))                        return { 38.f, 40.f, 30.f,  0.f };
        if (S == TEXT("head"))                                  return { 42.f, 42.f, 32.f,  0.f };
        if (S.StartsWith(TEXT("tail_")))                        return { 52.f, 52.f, 28.f,  0.f };
        if (S.StartsWith(TEXT("upperarm_")))                    return { 52.f, 68.f, 28.f,  8.f }; // Wide lateral splay onto earth!
        if (S.StartsWith(TEXT("forearm_")))                     return { 44.f, 10.f, 12.f, 42.f }; // Canine Elbow: bends strictly FORWARD!
        if (S.StartsWith(TEXT("hand_")))                        return { 56.f, 10.f, 12.f, 54.f }; // Canine Carpus: folds strictly BACKWARD!
        if (S.StartsWith(TEXT("thigh_")))                       return { 54.f, 68.f, 28.f, 16.f }; // Wide lateral splay onto earth!
        if (S.StartsWith(TEXT("calf_")))                        return { 46.f, 10.f, 12.f, 44.f }; // Canine Stifle: bends strictly BACKWARD!
        if (S.StartsWith(TEXT("hock_")))                        return { 48.f, 10.f, 12.f, 46.f }; // Canine Hock: folds strictly FORWARD!
        return { 22.f, 16.f, 12.f, 0.f };
    };

    for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        const FName Name = Asset->SkeletalBodySetups[I]->BoneName;
        if (Name == TEXT("root")) continue;
        const int32 Bone = Ref.FindBoneIndex(Name);
        int32 Parent = Ref.GetParentIndex(Bone);
        while (Parent >= 0 && Asset->FindBodyIndex(Ref.GetBoneName(Parent)) == INDEX_NONE)
        {
            Parent = Ref.GetParentIndex(Parent);
        }
        if (Parent < 0) continue;
        const FName ParentName = Ref.GetBoneName(Parent);
        const bool bRootJoint = (ParentName == TEXT("root"));

        FVector Shaft = RefCaps[I].HalfAxis.GetSafeNormal();
        if (Shaft.IsNearlyZero())
        {
            Shaft = (Frames[Bone].GetLocation() - Frames[Parent].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, Upright);
        }

        const FString NS = Name.ToString();
        FVector BendDir = Upright;
        if (NS.StartsWith(TEXT("forearm_")) || NS.StartsWith(TEXT("hock_"))
            || NS.StartsWith(TEXT("upperarm_")) || NS.StartsWith(TEXT("thigh_")))
        {
            BendDir = Forward;
        }
        else if (NS.StartsWith(TEXT("hand_")) || NS.StartsWith(TEXT("calf_")))
        {
            BendDir = -Forward;
        }
        BendDir = (BendDir - Shaft * FVector::DotProduct(BendDir, Shaft)).GetSafeNormal(UE_SMALL_NUMBER, LeftDir);

        const FQuat ChildAnchorQ = FRotationMatrix::MakeFromXY(Shaft, BendDir).ToQuat();
        const FQuadJointLim Lim = LimitsFor(NS);
        const FQuat ParentAnchorQ = bRootJoint
            ? ChildAnchorQ
            : (ChildAnchorQ * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Lim.HingeOffset))).GetNormalized();

        const FTransform ChildAnchor(ChildAnchorQ, Frames[Bone].GetLocation());
        const FTransform ParentAnchor(ParentAnchorQ, Frames[Bone].GetLocation());

        UPhysicsConstraintTemplate* Joint = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
        FConstraintInstance& C = Joint->DefaultInstance;
        C.JointName = Name;
        C.ConstraintBone1 = Name;
        C.ConstraintBone2 = ParentName;
        C.SetRefFrame(EConstraintFrame::Frame1, ChildAnchor.GetRelativeTransform(Frames[Bone]));
        C.SetRefFrame(EConstraintFrame::Frame2, ParentAnchor.GetRelativeTransform(Frames[Parent]));
        C.SetLinearXLimit(LCM_Locked, 0.f);
        C.SetLinearYLimit(LCM_Locked, 0.f);
        C.SetLinearZLimit(LCM_Locked, 0.f);
        C.SetAngularSwing1Limit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.Swing1);
        C.SetAngularSwing2Limit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.Swing2);
        C.SetAngularTwistLimit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.Twist);
        C.SetLinearBreakable(false, 0.f);
        C.SetAngularBreakable(false, 0.f);
        C.SetDisableCollision(true);
        // Angular projection OFF (0.0) so canine legs yield softly to gravity instead of locking into push-up crutches!
        C.SetProjectionParams(true, 0.28f, 0.f, 1.6f, 180.f);
        Asset->ConstraintSetup.Add(Joint);
        Asset->DisableCollision(I, Asset->FindBodyIndex(ParentName));
    }

    // 4) Suppress rest-pose overlaps, torso self-contact, tail-to-hind contact, and left/right sibling limb wedging!
    for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        for (int32 J = I + 1; J < Asset->SkeletalBodySetups.Num(); ++J)
        {
            const FString NA = Asset->SkeletalBodySetups[I]->BoneName.ToString();
            const FString NB = Asset->SkeletalBodySetups[J]->BoneName.ToString();
            auto IsFront = [](const FString& S) { return S.StartsWith(TEXT("upperarm_")) || S.StartsWith(TEXT("forearm_")) || S.StartsWith(TEXT("hand_")); };
            auto IsHind  = [](const FString& S) { return S.StartsWith(TEXT("thigh_")) || S.StartsWith(TEXT("calf_")) || S.StartsWith(TEXT("hock_")); };
            auto IsAxial = [](const FString& S) { return S == TEXT("pelvis") || S.StartsWith(TEXT("spine_")) || S == TEXT("chest") || S.StartsWith(TEXT("neck_")) || S == TEXT("head"); };
            auto IsTail  = [](const FString& S) { return S.StartsWith(TEXT("tail_")); };

            bool bDisable = (NA == TEXT("root") || NB == TEXT("root"));
            if (!bDisable)
            {
                if ((IsFront(NA) && IsFront(NB)) || (IsHind(NA) && IsHind(NB))
                    || (IsAxial(NA) && IsAxial(NB)) || (IsTail(NA) && IsTail(NB))
                    || (IsTail(NA) && (NB == TEXT("pelvis") || IsHind(NB)))
                    || (IsTail(NB) && (NA == TEXT("pelvis") || IsHind(NA)))
                    || ((NA == TEXT("chest") || NA == TEXT("spine_03") || NA == TEXT("pelvis") || NA == TEXT("spine_01")) && (NA.StartsWith(TEXT("upperarm_")) || NB.StartsWith(TEXT("upperarm_")) || NB.StartsWith(TEXT("thigh_"))))
                    || ((NB == TEXT("chest") || NB == TEXT("spine_03") || NB == TEXT("pelvis") || NB == TEXT("spine_01")) && (NA.StartsWith(TEXT("upperarm_")) || NA.StartsWith(TEXT("thigh_")))))
                {
                    bDisable = true;
                }
            }
            if (!bDisable)
            {
                const FRefCap& CA = RefCaps[I];
                const FRefCap& CB = RefCaps[J];
                FVector NearA, NearB;
                FMath::SegmentDistToSegmentSafe(
                    CA.Center - CA.HalfAxis, CA.Center + CA.HalfAxis,
                    CB.Center - CB.HalfAxis, CB.Center + CB.HalfAxis,
                    NearA, NearB);
                bDisable = FVector::DistSquared(NearA, NearB) < FMath::Square(CA.Radius + CB.Radius + 2.0);
            }
            if (bDisable)
            {
                Asset->DisableCollision(I, J);
            }
        }
    }

    Asset->UpdateBoundsBodiesArray();
    Asset->RefreshPhysicsAssetChange();
    Asset->PreviewSkeletalMesh = InMesh;
    Asset->MarkPackageDirty();
    InMesh->MarkPackageDirty();
    UE_LOG(LogTemp, Display, TEXT("FOREST_WOLF_PHYSICS_PREPARED bodies=%d constraints=%d"),
        Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
    return Asset->SkeletalBodySetups.Num() >= 22 && Asset->ConstraintSetup.Num() >= 20;
#else
    (void)InMesh;
    return false;
#endif
}

bool AForestWolfMonster::ConfigureForestWolfAnimSet(
    UQuadrupedAnimationSet* AnimSet,
    USkeletalMesh* ReferenceMesh,
    UAnimSequence* IdleSeq,
    UAnimSequence* WalkSeq,
    UAnimSequence* TrotSeq,
    UAnimSequence* RunSeq)
{
#if WITH_EDITOR
    if (!AnimSet || !ReferenceMesh || !IdleSeq || !WalkSeq || !TrotSeq || !RunSeq) return false;
    AnimSet->Modify();
    AnimSet->ReferenceMesh = ReferenceMesh;
    AnimSet->WalkSpeed = 100.f;
    AnimSet->TrotSpeed = 240.f;
    AnimSet->RunSpeed = 450.f;
    AnimSet->WalkPhaseOffset = 0.f;
    AnimSet->TrotPhaseOffset = 0.f;
    AnimSet->RunPhaseOffset = 0.f;
    AnimSet->FullTurnYawRate = 200.f;

    auto SetLoopAction = [AnimSet](FName Name, UAnimSequence* Seq)
    {
        FQuadrupedTemplateAction& Entry = AnimSet->Actions.FindOrAdd(Name);
        Entry.Sequence = Seq;
        Entry.bLoop = true;
        Entry.bHoldLastPose = false;
        Entry.bTerminal = false;
        Entry.NextAction = NAME_None;
        Entry.BlendSeconds = 0.15f;
        Entry.PlayRate = 1.f;
        Entry.ContactStartSeconds = -1.f;
        Entry.ContactEndSeconds = -1.f;
    };
    SetLoopAction(TEXT("Idle"), IdleSeq);
    SetLoopAction(TEXT("Walk"), WalkSeq);
    SetLoopAction(TEXT("Trot"), TrotSeq);
    SetLoopAction(TEXT("Run"),  RunSeq);
    AnimSet->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}

bool AForestWolfMonster::ConfigureForestWolfBatch2Actions(
    UQuadrupedAnimationSet* AnimSet,
    const TMap<FName, UAnimSequence*>& Clips)
{
#if WITH_EDITOR
    if (!AnimSet) return false;
    AnimSet->Modify();

    auto SetAction = [&](FName Name, bool bLoop, bool bHold, bool bTerminal, float Blend, float ContactStart = -1.f, float ContactEnd = -1.f)
    {
        UAnimSequence* const* Found = Clips.Find(Name);
        if (!Found || !(*Found)) return;
        FQuadrupedTemplateAction& Entry = AnimSet->Actions.FindOrAdd(Name);
        Entry.Sequence = *Found;
        Entry.bLoop = bLoop;
        Entry.bHoldLastPose = bHold;
        Entry.bTerminal = bTerminal;
        Entry.NextAction = NAME_None;
        Entry.BlendSeconds = Blend;
        Entry.PlayRate = 1.f;
        Entry.ContactStartSeconds = ContactStart;
        Entry.ContactEndSeconds = ContactEnd;
    };

    SetAction(TEXT("WalkTurnLeft"),     true,  false, false, 0.15f);
    SetAction(TEXT("WalkTurnRight"),    true,  false, false, 0.15f);
    SetAction(TEXT("RunTurnLeft"),      true,  false, false, 0.12f);
    SetAction(TEXT("RunTurnRight"),     true,  false, false, 0.12f);
    SetAction(TEXT("TurnInPlaceLeft"),  true,  false, false, 0.12f);
    SetAction(TEXT("TurnInPlaceRight"), true,  false, false, 0.12f);
    SetAction(TEXT("IdleAlert"),        true,  false, false, 0.15f);
    SetAction(TEXT("Howl"),             false, false, false, 0.18f);
    SetAction(TEXT("AttackBite"),       false, false, false, 0.09f, 0.40f, 0.88f); // ER_DoubleSnapBite (2-hit: 0.40..0.56 & 0.70..0.88)
    SetAction(TEXT("AttackRunBite"),    false, false, false, 0.08f, 0.22f, 0.44f); // ER_DashCarveBite
    SetAction(TEXT("AttackPounce"),     false, false, false, 0.10f, 0.48f, 0.80f); // AttackPounce V2.1 pass-through
    SetAction(TEXT("AttackClaw"),       false, false, false, 0.09f, 0.45f, 0.66f); // ER_RearSlamStrike
    SetAction(TEXT("HitFront"),         false, false, false, 0.07f);
    SetAction(TEXT("HitLeft"),          false, false, false, 0.07f);
    SetAction(TEXT("HitRight"),         false, false, false, 0.07f);
    SetAction(TEXT("StunLoop"),         true,  false, false, 0.15f);
    SetAction(TEXT("Death"),            false, true,  true,  0.08f);

    AnimSet->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}
