#include "ForestWolfMonster.h"
#include "MonsterMeleeFootwork.h"

#include "FPSCombatHealthComponent.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterTargeting.h"
#include "MonsterMeleeSpacing.h"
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
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
constexpr TCHAR ForestWolfAnimSetPath[] = TEXT("/Game/Monsters/ForestWolf/DA_ForestWolf_AnimSet.DA_ForestWolf_AnimSet");
constexpr TCHAR ForestWolfMeshPath[]    = TEXT("/Game/Monsters/ForestWolf/SK_ForestWolf.SK_ForestWolf");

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

// Crisp 0.10s (6-frame) mortal shock recoil before Powered Ragdoll V3 takes over with live animation motor tracking!
constexpr float ForestWolfDeathRagdollLeadSeconds = 0.10f;

TAutoConsoleVariable<int32> CVarForestWolfDeathRagdoll(
    TEXT("fps.ForestWolf.DeathRagdoll"), 1,
    TEXT("Toggle Powered Ragdoll V3 on ForestWolf (1=Powered Ragdoll V3, 0=Animated fallback)."),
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

    WalkSpeed = 125.f;  // +25% base movement speed (100 -> 125 cm/s)
    ChaseSpeed = 565.f; // +25% hunting pursuit gallop (450 -> 565 cm/s; matches Run V9 28f / 2.64m stride!)
    AggroRadius = 1800.f;  // Miner standard aggro/leash radii
    LeashRadius = 3600.f;
    bUsePredictiveHunting = true;
    // Direct apex-predator charge: disable AWolfMonster's inherited 1.7 m sideways APS arc detour
    // so ForestWolf sprints dead-straight at its prey instead of swerving and recalibrating every repath!
    ArcPathing.ArcStrength = 0.f;
    ArcPathing.ArcMidPoints = 0;
    ArcPathing.LaneOffset = 0.f;

    // First-Person Readable Canine Combat Spacing (V2.1 Wide-Jaw Zero-Foot-Drift Kit):
    BiteTriggerRange = 250.f;
    BiteContactSlack = 55.f;
    BiteContactAngle = 145.f;
    ContactRadius = 38.f;
    BiteWindup = 0.f;      // Authored combat clips contain full anticipation -> zero IdleAlert freeze!
    BiteRecovery = 0.14f;  // Natural post-attack settle before resuming combat stalk
    BiteCooldown = 1.65f;  // -40% melee attack frequency (0.93s -> 1.65s full cycle = ~0.60..0.83s breather between attacks!)
    MeleeCameraClearance = MonsterMeleeSpacing::ForestBiteGap;

    // Preserve the 64-frame leap, but clear one shoulder before landing behind.
    PounceMinRange = 320.f;
    PounceMaxRange = 620.f;
    PounceWindup = 0.f;    // Zero IdleAlert pause; launches seamlessly out of sprint!
    PounceRecovery = 0.18f;
    PounceCooldown = 5.3f; // -40% pounce frequency (3.2s -> 5.3s) for balanced combat pacing!
    PounceTravelStart = 0.16f;
    PounceTravelEnd = 0.60f;
    PounceArcHeight = 76.f;
    PounceStandOff = 145.f; // Wall-backed fallback stand-off if no walkable space exists behind victim!
    PounceOvershootDistance = 125.f;
    PounceLeadStrength = 0.90f;
    PounceContactReach = 175.f;
    PounceContactAngle = 150.f;
    HuntingHeightTolerance = 145.f; // Matches Miner ramp/stair vertical reach parity!

    // ForestWolf uses Powered Ragdoll V3 exclusively (0.10s shock recoil -> 25 rigid bodies + 24 canine hinges).
    DeathAnimationFraction = 0.10f;
    WoundAppearance->bEnabled = false;

    Tags.Add(TEXT("ForestWolf"));

    // Reuse Nurse navigation clearance profile so no NavMesh rebuild is required.
    auto* Move = GetCharacterMovement();
    Move->MaxWalkSpeed = ChaseSpeed;
    Move->BrakingDecelerationWalking = 2400.f; // Smooth ~0.24s Run->Trot->Walk->Idle settle without 1-frame brake snap
    Move->RotationRate = FRotator(0.f, 340.f, 0.f);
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
    DOREPLIFETIME(AForestWolfMonster, ReplicatedAimTarget);
    DOREPLIFETIME(AForestWolfMonster, ReplicatedDeathHitZone);
    DOREPLIFETIME(AForestWolfMonster, ReplicatedDeathImpulseDir);
}

const APawn* AForestWolfMonster::GetAimTargetForPresentation() const
{
    return HasAuthority() ? ActiveAttackTarget() : ReplicatedAimTarget.Get();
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
        // Disable UE default URO (which drops a 90 cm wolf to 15-30 fps stop-motion past ~2.5 m without interpolation!).
        // Instead, UMonsterPresentationBudget gives 100% native 60-120+ fps within 22 m combat range and auto-throttles
        // distant wolves (30 fps @ 22-52 m, 15 fps @ >52 m), while OnlyTickPoseWhenRendered keeps off-screen & server cost 0 ms!
        M->bEnableUpdateRateOptimizations = false;
        M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    }
    if (CorpseRagdoll)
    {
        CorpseRagdoll->bAllowClientPresentation = true;
    }
}

bool AForestWolfMonster::ShouldPlaySoftDeathLeadIn() const
{
    return false;
}

bool AForestWolfMonster::UsesCustomSchemeCDeath() const
{
    return true;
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
    if (HasAuthority())
    {
        // Replicate locked target across ALL active combat/pursuit/stalk/recovery/howl states
        // (cleared only when Dead, Returning home, Fleeing, or target lost) so clients aim continuously!
        APawn* DesiredAimTarget = (!Dead() && State != EWolfState::Returning && State != EWolfState::Flee)
            ? ActiveAttackTarget()
            : nullptr;
        if (ReplicatedAimTarget.Get() != DesiredAimTarget)
        {
            ReplicatedAimTarget = DesiredAimTarget;
            ForceNetUpdate();
        }
    }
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
    // Capture airborne state AND live sprint / pounce velocity BEFORE StopMovementImmediately()/DisableMovement()
    // zeroes them so wolves shot mid-charge or mid-pounce launch immediately into Powered Ragdoll V3 with true momentum!
    UCharacterMovementComponent* Move = GetCharacterMovement();
    const bool bAirborneAtDeath = Move && (Move->IsFalling() || Move->IsFlying());
    DeathPresentationElapsed = bAirborneAtDeath ? ForestWolfDeathRagdollLeadSeconds : 0.f;
    RecordedDeathPelvisVel = GetVelocity().GetClampedToMaxSize(360.f);
    RecordedDeathPelvisAngVel = FVector::ZeroVector;

    if (Move)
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
    DeathMuscleDecay = FMonsterMuscleDecayState{};
    DeathMuscleDecay.HitZone = static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone);
    MonsterRagdollPhysics::ApplyCorpsePhysicsTuning(M, TEXT("pelvis"), Profile, DeathMuscleDecay);
    if (DeathMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
    }

    M->SetEnableGravity(true);
    // Powered Ragdoll V3: keep A_ForestWolf_Death playing live while SLERP orientation drive is active
    // so Chaos motors continuously track the wolf's dying struggle/collapse against real bullets & terrain!
    const bool bPowered = DeathMuscleDecay.bEnabled && DeathMuscleDecay.bPoweredAnimationDrive;
    M->bPauseAnims = !bPowered;
    M->bUpdateJointsFromAnimation = bPowered;
    M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    M->SetAllBodiesSimulatePhysics(true);
    M->SetSimulatePhysics(true);
    M->SetAllBodiesPhysicsBlendWeight(1.0f);
    if (DeathMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
    }

    // True directional ballistic kill momentum:
    //   - Linear velocity carries true shot knockback + sprint/pounce momentum
    //   - Roll torque acts around the canine longitudinal spine axis toward the shot's lateral exit side
    //     so frontal chest/head shots collapse naturally onto the left or right flank instead of pitching
    //     nose-down / somersaulting backward over the head!
    const FVector RightDir = GetActorRightVector().GetSafeNormal2D();
    FVector ImpulseDir = FVector(ReplicatedDeathImpulseDir).GetSafeNormal2D();
    if (ImpulseDir.IsNearlyZero()) ImpulseDir = RightDir;
    const float SideDot = FVector::DotProduct(ImpulseDir, RightDir);
    const float LateralSign = (SideDot >= -0.02f) ? 1.f : -1.f;
    const FVector RollDir = (RightDir * LateralSign * 0.92f + ImpulseDir * 0.22f).GetSafeNormal2D();
    const FVector LaunchVel = (RecordedDeathPelvisVel * 0.68f + ImpulseDir * 105.f + FVector(0.f, 0.f, -20.f)).GetClampedToMaxSize(320.f);
    const FVector RollAxis = FVector::CrossProduct(FVector::UpVector, RollDir).GetSafeNormal();
    const float RollSpin = (FMath::Abs(SideDot) >= 0.45f) ? 1.65f : 1.45f;
    const FVector LaunchAngVel = (RecordedDeathPelvisAngVel * 0.45f + RollAxis * RollSpin).GetClampedToMaxSize(2.6f);

    UAnimSequence* DeathClipObj = AnimationSet ? AnimationSet->FindSequence(TEXT("Death")) : nullptr;
    MonsterRagdollPhysics::BeginPerBoneHandoff(
        M,
        TEXT("pelvis"),
        DeathClipObj,
        DeathPresentationElapsed,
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
                const FVector AnimPelvisVel = (CurPelvis.GetLocation() - PrevDeathPelvisWorld.GetLocation()) / DeltaSeconds;
                // Preserve captured sprint/pounce horizontal momentum instead of overwriting it with in-place anim delta!
                if (RecordedDeathPelvisVel.SizeSquared2D() < 400.f)
                {
                    RecordedDeathPelvisVel = AnimPelvisVel;
                }
                else
                {
                    RecordedDeathPelvisVel.Z = FMath::Min(RecordedDeathPelvisVel.Z, AnimPelvisVel.Z);
                }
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

    // Phase 2: Active Powered Ragdoll V3 (live A_ForestWolf_Death SLERP drive -> impact muscle cut -> passive dead-weight drape!)
    DeathRagdollAge += DeltaSeconds;
    if (DeathMuscleDecay.bEnabled && DeathMuscleDecay.bPoweredAnimationDrive && !DeathMuscleDecay.bOrientationDisabled)
    {
        const float ClipLen = FMath::Max(0.1f, ClipLength(TEXT("Death")));
        if (auto* Anim = Animation())
        {
            if (Anim->ActiveAction != TEXT("Death")) Anim->PlayTemplateAction(TEXT("Death"), true);
            Anim->SetActionTime(FMath::Min(DeathPresentationElapsed, ClipLen));
            Anim->SyncPoseTransition(DeathPresentationElapsed);
        }
    }
    MonsterRagdollPhysics::LimitHandoffSpeed(M, DeathRagdollHandoff, DeltaSeconds);
    if (DeathMuscleDecay.bEnabled)
    {
        bool bPelvisOnGround = DeathMuscleDecay.bTorsoGrounded;
        if (!bPelvisOnGround && DeathMuscleDecay.ElapsedSeconds >= 0.24f)
        {
            FHitResult ImpactFloor;
            if (MonsterRagdollPhysics::FindGround(M, TEXT("pelvis"), ImpactFloor))
            {
                const FVector PelLoc = MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("pelvis")).GetLocation();
                bPelvisOnGround = (PelLoc.Z - ImpactFloor.ImpactPoint.Z) <= 22.f;
            }
        }
        MonsterRagdollPhysics::UpdateMuscleDecay(M, DeathMuscleDecay, DeltaSeconds, bPelvisOnGround);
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
    const bool bSlow = MonsterRagdollPhysics::IsSettled(M, 14.f, 0.45f);
    DeathRagdollStableAge = (bGrounded && bSlow) ? (DeathRagdollStableAge + ProbeDt) : 0.f;

    if ((DeathRagdollAge >= 1.25f && DeathRagdollStableAge >= 0.40f) || DeathRagdollAge >= 5.5f)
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
    M->bUpdateJointsFromAnimation = false;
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
    const bool bHasRunBite   = AnimationSet && AnimationSet->FindAction(TEXT("AttackRunBite")) != nullptr;
    const bool bHasClaw      = AnimationSet && AnimationSet->FindAction(TEXT("AttackClaw")) != nullptr;
    const bool bHasQuickBite = AnimationSet && AnimationSet->FindAction(TEXT("AttackQuickBite")) != nullptr;

    // Natural distance & speed-driven 4-move canine melee routing (zero mechanical back-to-back repeats):
    //   1 = ER_DashCarveBite  (running or mid-far 210..380 cm: +96 cm momentum-preserving lunge-bite)
    //   3 = AttackQuickBite   (point-blank <= 185 cm: 0.75s fast bite, 0 cm slide, zero foot drift!)
    //   2 = AttackClaw        (single right-forepaw cleave, 0.92s, +26 cm ground-locked stride)
    //   0 = ER_DoubleSnapBite (fast 0.98s serpentine 2-hit carving bite, +24/+26 cm alternating steps)
    if (bHasRunBite && ((CurSpeed >= 220.f && Distance2D >= 220.f) || Distance2D >= 250.f) && ActiveMeleeVariant != 1)
    {
        ActiveMeleeVariant = 1;
    }
    else if (Distance2D <= 185.f)
    {
        if (bHasQuickBite && ActiveMeleeVariant != 3 && (MeleeCycleCounter % 3 != 2 || !bHasClaw))
        {
            ActiveMeleeVariant = 3;
        }
        else if (bHasClaw && ActiveMeleeVariant != 2)
        {
            ActiveMeleeVariant = 2;
        }
        else
        {
            ActiveMeleeVariant = bHasQuickBite ? 3 : 0;
        }
    }
    else
    {
        const uint8 Slot = static_cast<uint8>(MeleeCycleCounter % 4);
        if ((Slot == 1) && bHasClaw && ActiveMeleeVariant != 2)
        {
            ActiveMeleeVariant = 2;
        }
        else if ((Slot == 3) && bHasQuickBite && ActiveMeleeVariant != 3)
        {
            ActiveMeleeVariant = 3;
        }
        else if (ActiveMeleeVariant == 0 && bHasClaw)
        {
            ActiveMeleeVariant = 2;
        }
        else
        {
            ActiveMeleeVariant = 0;
        }
    }
    ++MeleeCycleCounter;
    ForceNetUpdate();
}

float AForestWolfMonster::ActiveMeleeContactAngle() const
{
    // AttackClaw (2) sweeps a wide 165-deg cleave cone; ER_DoubleSnapBite (0) sweeps 155-deg carving arc!
    if (ActiveMeleeVariant == 2) return 165.f;
    if (ActiveMeleeVariant == 0) return 155.f;
    return BiteContactAngle;
}

bool AForestWolfMonster::IsMeleeContactTimeAllowed(float SourceSeconds) const
{
    // ER_DoubleSnapBite V2.1 (0) has 2 wide-jaw bite windows separated by the 0.36..0.50s smooth recoil turn!
    if (ActiveMeleeVariant == 0)
    {
        return (SourceSeconds >= 0.22f && SourceSeconds <= 0.36f)
            || (SourceSeconds >= 0.50f && SourceSeconds <= 0.66f);
    }
    return true;
}

bool AForestWolfMonster::ShouldResetComboContact(float PreviousSeconds, float CurrentSeconds) const
{
    // Re-arm damage right as ER_DoubleSnapBite V2.1 transitions out of recoil into Hit 2 (t=0.44s)!
    return ActiveMeleeVariant == 0 && PreviousSeconds < 0.44f && CurrentSeconds >= 0.44f;
}

bool AForestWolfMonster::ShouldAllowComboReAimTracking(float SourceSeconds) const
{
    // Smooth rate-limited yaw tracking (ZERO 0-frame teleport snap!):
    //   - ER_DoubleSnapBite V2.1 mid-combo recoil (0.35..0.48s)
    //   - AttackPounce V3.1 post-touchdown landing recovery (0.72..1.05s) so wolf pivots right back onto player!
    if (State == EWolfState::Bite && ActiveMeleeVariant == 0)
    {
        return SourceSeconds >= 0.35f && SourceSeconds <= 0.48f;
    }
    if (State == EWolfState::Pounce)
    {
        return SourceSeconds >= 0.72f;
    }
    return false;
}

float AForestWolfMonster::ActiveMeleeDamageScale() const
{
    if (ActiveMeleeVariant == 2) return 1.10f; // AttackClaw V3.2 heavy single-paw cleave
    if (ActiveMeleeVariant == 1) return 1.05f; // ER_DashCarveBite V2.1 charging lunge-bite
    if (ActiveMeleeVariant == 3) return 0.90f; // AttackQuickBite V3.1 fast point-blank snap
    // ER_DoubleSnapBite V2.1 two-beat combo: Hit 1 = 0.65x carving bite, Hit 2 = 0.80x finisher chomp!
    return (StateSeconds - BiteWindup >= 0.44f) ? 0.80f : 0.65f;
}

float AForestWolfMonster::MeleeMinStandOff(const APawn* Victim) const
{
    float TargetR = 34.f, TargetHH = 88.f;
    if (IsValid(Victim))
    {
        MonsterTargeting::ContactBody(Victim)->GetSimpleCollisionCylinder(TargetR, TargetHH);
    }
    const auto* Contacts=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr;
    const float Front=Contacts ? Contacts->GetEnvelopeExtentAlongDir(this,GetActorForwardVector()) : 0.f;
    const float Desired=FMath::Max(MonsterMeleeSpacing::CanineFront,Front)+TargetR+
        FMath::Max(MonsterMeleeSpacing::ForestBiteGap,MeleeCameraClearance);
    return FMath::Min(Desired,BiteTriggerRange+TargetR-8.f);
}

void AForestWolfMonster::AdvanceMeleeLunge(float PreviousSeconds, float CurrentSeconds)
{
    if (!HasAuthority() || State != EWolfState::Bite || CurrentSeconds <= PreviousSeconds) return;
    UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Move || !Move->IsMovingOnGround()) return;

    const FVector Dir = ActiveAttackDirection().GetSafeNormal2D();
    if (Dir.IsNearlyZero()) return;

    // Exact 1:1 ground-locked capsule displacement curves matching canine_combat_v2_attacks.py CAPSULE_PROFILES_CM:
    //   - AttackQuickBite   (3):   0 cm (point-blank stationary anchor + real lifted front lunge step!)
    //   - AttackClaw        (2): +26 cm smoothstep across 0.16..0.34s
    //   - ER_DoubleSnapBite (0): +24 cm @ 0.14..0.28s + +26 cm @ 0.42..0.56s (total +50 cm alternating steps!)
    //   - ER_DashCarveBite  (1): +96 cm carry_in (1.5a - 0.5a^3) across 0.00..0.38s (preserves 379 cm/s sprint entry!)
    auto EvalSmoothstep = [&](float StartT, float EndT, float TotalDist) -> float
    {
        const float A0 = FMath::Clamp((PreviousSeconds - StartT) / FMath::Max(0.01f, EndT - StartT), 0.f, 1.f);
        const float A1 = FMath::Clamp((CurrentSeconds  - StartT) / FMath::Max(0.01f, EndT - StartT), 0.f, 1.f);
        const float S0 = A0 * A0 * (3.f - 2.f * A0);
        const float S1 = A1 * A1 * (3.f - 2.f * A1);
        return TotalDist * (S1 - S0);
    };
    auto EvalCarryIn = [&](float StartT, float EndT, float TotalDist) -> float
    {
        const float A0 = FMath::Clamp((PreviousSeconds - StartT) / FMath::Max(0.01f, EndT - StartT), 0.f, 1.f);
        const float A1 = FMath::Clamp((CurrentSeconds  - StartT) / FMath::Max(0.01f, EndT - StartT), 0.f, 1.f);
        const float S0 = 1.5f * A0 - 0.5f * A0 * A0 * A0;
        const float S1 = 1.5f * A1 - 0.5f * A1 * A1 * A1;
        return TotalDist * (S1 - S0);
    };

    if (ActiveMeleeVariant==0)
        MonsterMeleeSpacing::Beat(this, ActiveAttackTarget(), PreviousSeconds, CurrentSeconds, .50f, MonsterMeleeSpacing::EStep::Assist, .36f);
    float DeltaDist = 0.f;
    if (ActiveMeleeVariant == 3)
    {
        return; // Point-blank quick bite: zero capsule slide!
    }
    else if (ActiveMeleeVariant == 1)
    {
        DeltaDist = EvalCarryIn(0.00f, 0.38f, 116.f);
    }
    else if (ActiveMeleeVariant == 2)
    {
        DeltaDist = EvalSmoothstep(0.16f, 0.34f, 26.f);
    }
    else
    {
        DeltaDist = EvalSmoothstep(0.15f, 0.29f, 24.f) + EvalSmoothstep(0.44f, 0.58f, 26.f);
    }
    if (DeltaDist <= 0.05f) return;

    // Preserve the authored stride until the snout reaches its viewing margin.
    APawn* Victim = ActiveAttackTarget();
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

    const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    if(Contacts)DeltaDist=Contacts->ClampMonsterStepToPlayers(this,Dir,DeltaDist,MonsterMeleeSpacing::ForestBiteGap);
    if(DeltaDist<=.05f)return;
    FHitResult Hit;
    const FVector MoveDelta = Dir * DeltaDist;
    Move->SafeMoveUpdatedComponent(MoveDelta, GetActorQuat(), true, Hit);
    if (Hit.bBlockingHit && Hit.Time < 0.99f)
    {
        FVector SlideDelta = FVector::VectorPlaneProject(MoveDelta * (1.f - Hit.Time), Hit.Normal);
        SlideDelta.Z = 0.f;
        if(Contacts)
        {
            const FVector Side=SlideDelta.GetSafeNormal2D();
            SlideDelta=Side*Contacts->ClampMonsterStepToPlayers(this,Side,float(SlideDelta.Size2D()),MonsterMeleeSpacing::ForestBiteGap);
        }
        if (SlideDelta.SizeSquared2D() > 0.25f)
        {
            FHitResult SlideHit;
            Move->SafeMoveUpdatedComponent(SlideDelta, GetActorQuat(), true, SlideHit);
        }
    }
    Move->bForceNextFloorCheck = true;
}

void AForestWolfMonster::AdvancePounceWindup(float PreviousSeconds, float CurrentSeconds)
{
    if (!HasAuthority() || State != EWolfState::Pounce || CurrentSeconds <= PreviousSeconds) return;
    UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Move || !Move->IsMovingOnGround()) return;

    const FVector Dir = ActiveAttackDirection().GetSafeNormal2D();
    if (Dir.IsNearlyZero()) return;

    // Seamless sprint-to-leap gather carry-in (+54 cm across 0.00..0.16s, v0=506 cm/s -> 0) matching AttackPounce V4!
    const float A0 = FMath::Clamp(PreviousSeconds / FMath::Max(0.01f, PounceTravelStart), 0.f, 1.f);
    const float A1 = FMath::Clamp(CurrentSeconds  / FMath::Max(0.01f, PounceTravelStart), 0.f, 1.f);
    const float S0 = 1.5f * A0 - 0.5f * A0 * A0 * A0;
    const float S1 = 1.5f * A1 - 0.5f * A1 * A1 * A1;
    float DeltaDist = 54.f * (S1 - S0);
    if (DeltaDist <= 0.05f) return;

    // Never slide past victim capsule during pre-takeoff gather or off a ledge
    if (APawn* Victim = ActiveAttackTarget(); IsValid(Victim))
    {
        const FVector ToVictim = MonsterTargeting::ContactBody(Victim)->GetActorLocation() - GetActorLocation();
        const float ProjDist = FVector::DotProduct(FVector(ToVictim.X, ToVictim.Y, 0.f), Dir);
        if (ProjDist > 0.f)
        {
            DeltaDist = FMath::Min(DeltaDist, FMath::Max(0.f, ProjDist - MeleeMinStandOff(Victim)));
        }
    }
    if(const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
        DeltaDist=Contacts->ClampMonsterStepToPlayers(this,Dir,DeltaDist,MonsterMeleeSpacing::ForestBiteGap);
    if (DeltaDist <= 0.05f) return;

    const FVector MoveDelta = Dir * DeltaDist;
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 60.f;
    FHitResult Floor;
    FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(ForestWolfPounceCarryFloor), false, this);
    FCollisionResponseParams FloorMask(GetCapsuleComponent()->GetCollisionResponseToChannels());
    FloorMask.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
    const FVector Probe = GetActorLocation() + MoveDelta + FVector(0.f, 0.f, 35.f);
    if (!GetWorld()->LineTraceSingleByChannel(Floor, Probe, Probe - FVector(0.f, 0.f, HalfH + 70.f),
        GetCapsuleComponent()->GetCollisionObjectType(),FloorParams,FloorMask)
        || !Move->IsWalkable(Floor))
    {
        return;
    }

    FHitResult Hit;
    Move->SafeMoveUpdatedComponent(MoveDelta, GetActorQuat(), true, Hit);
    Move->bForceNextFloorCheck = true;
}

void AForestWolfMonster::AdjustPounceAirSteering(const FVector& Origin, float Alpha, float DeltaSourceSeconds, FVector& InOutDirection, FVector& InOutEndPoint)
{
    // Fair dodgeable mid-air predatory lock-on: smoothly curves heading around launch Origin during first 55% of flight
    // at <= 55 deg/s, strictly clamped within +/-16 deg of launch heading (0.000 cm discontinuity; timely sidesteps dodge cleanly!).
    if (!HasAuthority() || Alpha > 0.55f || DeltaSourceSeconds <= SMALL_NUMBER) return;
    APawn* Victim = ActiveAttackTarget();
    if (!IsValid(Victim)) return;
    if (const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>(); Vitals && Vitals->IsDead()) return;

    const float RemainFlight = FMath::Max(0.f, (1.f - Alpha) * (PounceTravelEnd - PounceTravelStart));
    const FVector LiveAim = PredictHuntingTarget(Victim, RemainFlight * 0.65f, 160.f);
    const FVector ToAim = (LiveAim - Origin).GetSafeNormal2D();
    if (ToAim.IsNearlyZero()) return;

    const float LaunchYaw = PounceLaunchDirection.Rotation().Yaw;
    const float CurYaw = InOutDirection.Rotation().Yaw;
    // Keep steering on the chosen shoulder. Homing to the centre would erase
    // the clearance of a safe trajectory during the first half of the jump.
    const float LaneYaw=FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(
        PounceLaneOffset/FMath::Max(1.f,float(FVector::Dist2D(Origin,LiveAim))),-.65f,.65f)));
    const float DesiredYaw = ToAim.Rotation().Yaw+LaneYaw;
    const float ClampedTargetYaw = LaunchYaw + FMath::Clamp(FMath::FindDeltaAngleDegrees(LaunchYaw, DesiredYaw), -16.f, 16.f);
    const float MaxStep = 55.f * DeltaSourceSeconds;
    const float DeltaYaw = FMath::Clamp(FMath::FindDeltaAngleDegrees(CurYaw, ClampedTargetYaw), -MaxStep, MaxStep);
    if (FMath::Abs(DeltaYaw) < 0.05f) return;

    const float TotalDist = FVector::Dist2D(Origin, InOutEndPoint);
    const FVector NewDir = FRotator(0.f, CurYaw + DeltaYaw, 0.f).Vector().GetSafeNormal2D();
    InOutDirection = NewDir;
    InOutEndPoint.X = Origin.X + NewDir.X * TotalDist;
    InOutEndPoint.Y = Origin.Y + NewDir.Y * TotalDist;
}

void AForestWolfMonster::AdvancePounceLandingSkid(float PreviousSeconds, float CurrentSeconds)
{
    // Inertial 4-paw dirt-skid brake (+45 cm decaying across 0.60..0.78s) eliminating rigid glass-wall landing stop!
    constexpr float SkidDuration = 0.18f;
    if (!HasAuthority() || State != EWolfState::Pounce || CurrentSeconds <= PreviousSeconds) return;
    const float StartT = PounceTravelEnd;
    const float EndT = PounceTravelEnd + SkidDuration;
    if (PreviousSeconds >= EndT) return;

    UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Move || Move->IsFlying()) return;

    const FVector Dir = ActiveAttackDirection().GetSafeNormal2D();
    if (Dir.IsNearlyZero()) return;

    const float A0 = FMath::Clamp((PreviousSeconds - StartT) / SkidDuration, 0.f, 1.f);
    const float A1 = FMath::Clamp((CurrentSeconds  - StartT) / SkidDuration, 0.f, 1.f);
    const float S0 = 1.5f * A0 - 0.5f * A0 * A0 * A0;
    const float S1 = 1.5f * A1 - 0.5f * A1 * A1 * A1;
    float DeltaDist = 45.f * (S1 - S0);
    if(const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
        DeltaDist=Contacts->ClampMonsterStepToPlayers(this,Dir,DeltaDist,MonsterMeleeSpacing::PounceGap,nullptr,true);
    if (DeltaDist <= 0.05f) return;

    const FVector MoveDelta = Dir * DeltaDist;
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 60.f;
    FHitResult Floor;
    FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(ForestWolfPounceSkidFloor), false, this);
    FCollisionResponseParams FloorMask(GetCapsuleComponent()->GetCollisionResponseToChannels());
    FloorMask.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
    const FVector Probe = GetActorLocation() + MoveDelta + FVector(0.f, 0.f, 35.f);
    if (!GetWorld()->LineTraceSingleByChannel(Floor, Probe, Probe - FVector(0.f, 0.f, HalfH + 75.f),
        GetCapsuleComponent()->GetCollisionObjectType(),FloorParams,FloorMask)
        || !Move->IsWalkable(Floor))
    {
        return; // Edge/cliff guard: stop cleanly instead of skidding off!
    }

    FHitResult Hit;
    Move->SafeMoveUpdatedComponent(MoveDelta, GetActorQuat(), true, Hit);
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
    if (State == EWolfState::Pounce)       { PushSpeed = 340.f; LiftSpeed = 110.f; EstDistCm = 135.f; }
    else if (ActiveMeleeVariant == 2)      { PushSpeed = 240.f; LiftSpeed =  60.f; EstDistCm =  90.f; } // AttackClaw V3.2 single-paw cleave!
    else if (ActiveMeleeVariant == 1)      { PushSpeed = 250.f; LiftSpeed =  60.f; EstDistCm =  95.f; } // ER_DashCarveBite V2 torpedo dash!
    else if (ActiveMeleeVariant == 3)      { PushSpeed = 155.f; LiftSpeed =  35.f; EstDistCm =  70.f; } // AttackQuickBite V3 snappy bite!
    else if (StateSeconds - BiteWindup >= 0.44f) { PushSpeed = 250.f; LiftSpeed =  60.f; EstDistCm =  95.f; } // ER_DoubleSnapBite V2.1 Hit 2 finisher!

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
    // Keep room for the wind-up, still inside CanBiteFrom's trigger.
    return FMath::Max(185.f, BiteTriggerRange - 15.f);
}

bool AForestWolfMonster::MaintainCombatSpacing(const APawn* Victim, float DeltaSeconds)
{
    if (!HasAuthority() || !IsValid(Victim) || Dead() || Busy() || DeltaSeconds <= KINDA_SMALL_NUMBER) return false;
    UCharacterMovementComponent* Move = GetCharacterMovement();
    if (!Move || !Move->IsMovingOnGround()) return false;

    const FVector VictimLoc = MonsterTargeting::ContactBody(Victim)->GetActorLocation();
    const FVector Away = (GetActorLocation() - VictimLoc).GetSafeNormal2D();
    if (Away.IsNearlyZero()) return false;

    // A separate lower threshold prevents alternating backstep/approach.
    const float Dist2D = FVector::Dist2D(GetActorLocation(), VictimLoc);
    const float EmergencyMin = MeleeMinStandOff(Victim)-20.f;
    if (Dist2D >= EmergencyMin) return false;

    float Step = FMath::Min(EmergencyMin - Dist2D, 165.f * DeltaSeconds);
    if(const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
    {
        if(Contacts->AreMutuallyPassthrough(this,Victim))return false;
        Step=Contacts->ClampMonsterStepToPlayers(this,Away,Step,MonsterMeleeSpacing::BystanderSkin);
    }
    if (Step <= 0.1f) return false;

    const FVector Delta = Away * Step;
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 60.f;
    FHitResult Floor;
    FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(ForestWolfSpacingFloor), false, this);
    FloorParams.AddIgnoredActor(Victim);
    const FVector Probe = GetActorLocation() + Delta + FVector(0.f, 0.f, 35.f);
    FCollisionResponseParams FloorMask(GetCapsuleComponent()->GetCollisionResponseToChannels());
    FloorMask.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
    if (!GetWorld()->LineTraceSingleByChannel(Floor, Probe, Probe - FVector(0.f, 0.f, HalfH + 70.f),
        GetCapsuleComponent()->GetCollisionObjectType(),FloorParams,FloorMask)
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
    const bool bStarted = Super::StartAttack(Victim);
    if (bStarted && HasAuthority())
    {
        ReplicatedAimTarget = Victim;
        ForceNetUpdate();
    }
    return bStarted;
}

bool AForestWolfMonster::BuildHuntingPounce(APawn* Victim, FVector& Landing) const
{
    if (!IsValid(Victim) || !HuntingSightFrom(Victim, GetActorLocation())) return false;
    const FVector Start = GetActorLocation();
    const FVector Position = MonsterTargeting::ContactBody(Victim)->GetActorLocation();
    const float Distance = FVector::Dist2D(Start, Position);
    const float Duration = PounceTravelEnd - PounceTravelStart;
    // The 54 cm gather has already been paid at the actual launch replan.
    const float Minimum=State==EWolfState::Pounce ? PounceMinRange-54.f : PounceMinRange;
    if (Distance < Minimum || Distance > PounceMaxRange || Duration <= SMALL_NUMBER) return false;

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
    const float FrontFallback = FMath::Max(PounceStandOff,MeleeMinStandOff(Victim));
    // The lane is tangent to a circle around the predicted player centre.
    // A lateral offset at the landing point alone would pass too close en route.
    const float Side=(GetUniqueID()&1 ? 1.f : -1.f)*(TargetR+MonsterMeleeSpacing::PassSideGap);
    struct FLane { float Offset; float Over; };
    const FLane Lanes[]={{Side,PrimaryOver},{-Side,PrimaryOver},{Side,MinBehindClearance},
                         {-Side,MinBehindClearance},{0.f,-FrontFallback}};
    struct FViewer { FVector Location; float Radius; };
    TArray<FViewer,TInlineAllocator<4>> Viewers;
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
    {
        const auto* PC=It->Get();
        const APawn* P=PC?PC->GetPawn().Get():nullptr;
        if(!MonsterTargeting::IsLivingOpponent(P))continue;
        float R=0.f,H=0.f;
        P->GetSimpleCollisionCylinder(R,H);
        const FVector At=P->GetActorLocation();
        if(FMath::Abs(At.Z-Start.Z)<=H+HalfH+PounceArcHeight)
            Viewers.Add({At,R+MonsterMeleeSpacing::PassSideGap-8.f});
    }
    const float TryHeights[]    = { PounceArcHeight, 54.f, 32.f };
    const int32 LeadCandidates  = Lead.IsNearlyZero(1.f) ? 1 : 3;
    const float MaxFlightDist   = PounceMaxRange + PrimaryOver + 60.f;

    for (const float TryHeight : TryHeights)
    {
        if (TryHeight > PounceArcHeight + 0.1f) continue;
        for (const FLane& Lane : Lanes)
        {
            for (int32 Cand = 0; Cand < LeadCandidates; ++Cand)
            {
                const FVector Aim = Position + Lead * (1.f - 0.5f * Cand);
                const float AimRange=float(FVector::Dist2D(Aim,Start));
                if(AimRange<=FMath::Abs(Lane.Offset)+1.f)continue;
                const float Angle=FMath::RadiansToDegrees(FMath::Asin(Lane.Offset/AimRange));
                const FVector Dir=(Aim-Start).GetSafeNormal2D().RotateAngleAxis(Angle,FVector::UpVector);
                const float Along=FMath::Sqrt(FMath::Max(0.f,AimRange*AimRange-Lane.Offset*Lane.Offset))+Lane.Over;
                if(Along<75.f)continue;
                FVector End=Start+Dir*Along;
                FVector Travel(End.X - Start.X, End.Y - Start.Y, 0.f);
                if (Travel.Size2D() > MaxFlightDist) continue;
                bool CutsThroughViewer=false;
                for(const auto& View:Viewers)
                {
                    const FVector Offset=View.Location-Start;
                    const double T=FMath::Clamp(FVector::DotProduct(Offset,Dir),0.,double(Along));
                    if((Offset-Dir*T).SizeSquared2D()<FMath::Square(View.Radius))
                    {CutsThroughViewer=true;break;}
                }
                if(CutsThroughViewer)continue;

                // Verify walkable hard floor at landing (ignoring Pawns so another character never fakes a floor!)
                End.Z = Victim->GetNavAgentLocation().Z;
                FHitResult Floor;
                if (!GetWorld()->LineTraceSingleByChannel(Floor, End + FVector(0.f, 0.f, 110.f),
                    End - FVector(0.f, 0.f, 175.f), Capsule->GetCollisionObjectType(), Params, HardResponse) || !Move->IsWalkable(Floor))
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

                // 16-segment continuous non-linear parabolic hard-surface sweep (matches PouncePathPoint 1:1!)
                bool bClear = true;
                FVector Prev = Start;
                for (int32 Step = 1; Step <= 16; ++Step)
                {
                    const float Alpha = Step / 16.f;
                    const float H = FMath::Pow(Alpha, 0.86f);
                    const float ZAlpha = FMath::Pow(Alpha, 0.92f);
                    const FVector Next = FMath::Lerp(Start, End, H) + FVector(0.f, 0.f, FMath::Sin(ZAlpha * PI) * TryHeight);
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
                const_cast<AForestWolfMonster*>(this)->PounceLaneOffset = Lane.Offset;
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
    const float ClampedA = FMath::Clamp(Alpha, 0.f, 1.f);
    // Explosive launch horizontal acceleration (Alpha^0.86) + crisp front-weighted ballistic arc (Alpha^0.92)!
    const float H = FMath::Pow(ClampedA, 0.86f);
    const float ZAlpha = FMath::Pow(ClampedA, 0.92f);
    return FMath::Lerp(Start, End, H) + FVector(0.f, 0.f, FMath::Sin(ZAlpha * PI) * Height);
}

float AForestWolfMonster::PounceFlightDuration(const FVector& Start, const FVector& End) const
{
    // High-pressure predatory missile speed (~1280 cm/s, clamped 0.34..0.48s — zero slow-mo floatiness!)
    const float Dist2D = FVector::Dist2D(Start, End);
    return FMath::Clamp(Dist2D / 1280.f, 0.34f, 0.48f);
}

void AForestWolfMonster::OnPounceFlightStarted()
{
    if (!HasAuthority()) return;
    PounceLaunchDirection = ActiveAttackDirection().GetSafeNormal2D();
    if (PounceLaunchDirection.IsNearlyZero()) PounceLaunchDirection = GetActorForwardVector().GetSafeNormal2D();
    bPendingRestorePouncePawnCollision = false;
    PounceRestoreWaitSeconds = 0.f;
    SetPouncePassThrough(!FMath::IsNearlyZero(PounceLaneOffset));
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
    // preserves hard world collisions. The eye guard stays active during a shoulder pass).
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
    if (ActiveMeleeVariant == 3 && AnimationSet && AnimationSet->FindAction(TEXT("AttackQuickBite")))
    {
        return TEXT("AttackQuickBite");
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
        if (S.StartsWith(TEXT("neck_")))                        return { 22.f, 22.f, 18.f,  0.f };
        if (S == TEXT("head"))                                  return { 26.f, 24.f, 20.f,  0.f };
        if (S.StartsWith(TEXT("tail_")))                        return { 52.f, 52.f, 28.f,  0.f };
        if (S.StartsWith(TEXT("upperarm_")))                    return { 48.f, 22.f, 16.f,  8.f }; // Natural canine shoulder flexion without inward belly clip
        if (S.StartsWith(TEXT("forearm_")))                     return { 44.f, 10.f, 10.f, 42.f }; // Canine Elbow: bends strictly FORWARD!
        if (S.StartsWith(TEXT("hand_")))                        return { 56.f, 10.f, 10.f, 54.f }; // Canine Carpus: folds strictly BACKWARD!
        if (S.StartsWith(TEXT("thigh_")))                       return { 44.f, 18.f, 14.f, 16.f }; // Natural canine hip flexion without inward belly clip
        if (S.StartsWith(TEXT("calf_")))                        return { 46.f, 10.f, 10.f, 44.f }; // Canine Stifle: bends strictly BACKWARD!
        if (S.StartsWith(TEXT("hock_")))                        return { 48.f, 10.f, 10.f, 46.f }; // Canine Hock: folds strictly FORWARD!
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
    AnimSet->WalkSpeed = 125.f;
    AnimSet->TrotSpeed = 300.f;
    AnimSet->RunSpeed = 565.f;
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
        Entry.BlendSeconds = 0.18f;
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
    SetAction(TEXT("AttackBite"),       false, false, false, 0.15f, 0.22f, 0.66f); // ER_DoubleSnapBite V2.3 (2-hit: 0.22..0.36 & 0.50..0.66)
    SetAction(TEXT("AttackRunBite"),    false, false, false, 0.12f, 0.18f, 0.38f); // ER_DashCarveBite V2.3 (+116 cm 565cm/s momentum lunge-bite)
    SetAction(TEXT("AttackPounce"),     false, false, false, 0.11f, 0.30f, 0.60f); // AttackPounce V4.1 (0.16..0.60s 1P throat-lock + +45cm dirt-skid)
    SetAction(TEXT("AttackClaw"),       false, false, false, 0.15f, 0.22f, 0.42f); // AttackClaw V3.3 (single right-paw cleave, +26 cm stride)
    SetAction(TEXT("AttackQuickBite"),  false, false, false, 0.14f, 0.20f, 0.36f); // AttackBite V3.2 (point-blank fast bite, 0 cm slide)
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
