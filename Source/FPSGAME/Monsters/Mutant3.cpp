#include "Mutant3.h"
#include "FatZombieAnimInstance.h"
#include "Mutant3GaitPhases.inl"
#include "MonsterCombatComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterRagdollPhysics.h"
#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/DamageEvents.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/BodyInstance.h"
#include "UObject/ConstructorHelpers.h"
#include "TimerManager.h"

AMutant3::AMutant3(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    GetCapsuleComponent()->InitCapsuleSize(34.f, 85.f);
    ConfigureFeralNavigation();
    // Feral predator takes a stronger bend than the shambling Nurse family.
    ArcPathing.ArcStrength = .7f; ArcPathing.ArcMidPoints = 4; ArcPathing.LaneOffset = 140.f;
    Tags.Remove(TEXT("NurseZombie")); Tags.Add(TEXT("Mutant3"));
    MaxHealth = 2000.f; AttackDamage = 40.f; WalkSpeed = 560.f;
    AttackRange = 150.f; ContactTime = .13f; ContactEnd = .25f;
    RecoveryTime = .65f; ExperienceReward = 482; Level = 9; Rank = EMonsterRank::Elite;
    // 韧性走类别×阶级基准表（MonsterCoreStats）；此处只保留表现参数。
    Combat->DizzyPlayRate = 1.05f;
    GetCharacterMovement()->MaxAcceleration = 1800.f;
    GetCharacterMovement()->BrakingDecelerationWalking = 1800.f;
    GetCharacterMovement()->RotationRate = FRotator(0, 540, 0);
    static ConstructorHelpers::FObjectFinder<USkeletalMesh> Model(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/SK_Mutant3_Claw.SK_Mutant3_Claw"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Idle(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_FeralIdle.A_Mutant3_FeralIdle"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Run(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_FeralRun.A_Mutant3_FeralRun"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Fast(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_FeralSprint.A_Mutant3_FeralSprint"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Attack(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_ClawA.A_Mutant3_ClawA"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> ClawB(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_ClawB.A_Mutant3_ClawB"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> ClawC(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_ClawC.A_Mutant3_ClawC"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Windup(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_PounceWindup.A_Mutant3_PounceWindup"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Flight(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_PounceFlight.A_Mutant3_PounceFlight"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Land(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_PounceLand.A_Mutant3_PounceLand"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Death(TEXT("/Game/Monsters/Mutant3Meshy/Animations/A_Mutant3_Death.A_Mutant3_Death"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> DeathV3(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/Animations/A_Mutant3_Death_V3.A_Mutant3_Death_V3"));
    static ConstructorHelpers::FObjectFinder<UAnimSequence> Stagger(TEXT("/Game/Monsters/Mutant3Meshy/Animations/A_Mutant3_Stagger.A_Mutant3_Stagger"));
    static ConstructorHelpers::FClassFinder<AAIController> AI(TEXT("/Game/Monsters/AI/BP_MonsterAIController"));
    VisualMesh = Model.Object; IdleClip = Idle.Object; WalkClip = Run.Object;
    RunningClip = Run.Object; FastRunClip = Fast.Object; AttackClip = Attack.Object; DeathClip = Death.Object;
    DeathClips.Reset();
    if (Death.Object) DeathClips.Add(Death.Object);
    if (DeathV3.Object) DeathClips.Add(DeathV3.Object);
    ClawClips = {Attack.Object, ClawB.Object, ClawC.Object};
    PounceWindupClip = Windup.Object; PounceFlightClip = Flight.Object; PounceLandClip = Land.Object;
    Combat->HitClip = Stagger.Object;
    if (AI.Succeeded()) AIControllerClass = AI.Class;
    AlignVisual();
}

void AMutant3::BeginPlay()
{
    ConfigureFeralNavigation();
    if (!Combat->HitClip)
        Combat->HitClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Monsters/Mutant3Meshy/Animations/A_Mutant3_Stagger.A_Mutant3_Stagger"));
    if (HasAuthority())
    {
        int32 ValidDeaths = 0;
        for (const TObjectPtr<UAnimSequence>& Candidate : DeathClips)
            if (Candidate) ++ValidDeaths;
        DeathClipVariant = ValidDeaths > 1 ? static_cast<uint8>(FMath::RandRange(0, FMath::Min(ValidDeaths - 1, 255))) : 0;
    }
    Super::BeginPlay();
    if (GetNetMode() != NM_DedicatedServer)
        OnCharacterMovementUpdated.AddDynamic(this, &ThisClass::UpdateFeralFloorOffset);
    InitializeSurfaceStreaming();
}

void AMutant3::ConfigureFeralNavigation()
{
    // Fit the existing Nurse navmesh physically, rather than selecting the
    // 62 cm HandBrain agent for a 36 cm capsule. Keep the 170 cm body height.
    GetCapsuleComponent()->SetCapsuleRadius(34.f);
    auto* Move = GetCharacterMovement();
    Move->SetUpdateNavAgentWithOwnersCollisions(false);
    auto& Agent = Move->GetNavAgentPropertiesRef();
    Agent.AgentRadius = 34.f;
    Agent.AgentHeight = 184.f;
    Agent.AgentStepHeight = 40.f;
}

void AMutant3::UpdateFeralFloorOffset(float DeltaSeconds, FVector OldLocation, FVector OldVelocity)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    auto* BodyMesh = GetMesh();
    auto* Move = GetCharacterMovement();
    if (State == ENurseState::Dead || BodyMesh->IsSimulatingPhysics() || BodyMesh->GetAttachParent() != GetCapsuleComponent() ||
        GetLocalRole() == ROLE_SimulatedProxy) return;
    // UE keeps a small collision clearance above its supporting floor. The
    // authored sole is at 0.3 cm, so remove only that native clearance from the
    // visual mesh. Delta application preserves the shared stair smoothing offset.
    const float Gap = Move->IsMovingOnGround() && Move->CurrentFloor.IsWalkableFloor()
        ? FMath::Max(0.f, Move->CurrentFloor.GetDistanceToFloor()) : 0.f;
    const FVector Offset = GetCapsuleComponent()->GetComponentTransform().InverseTransformVector(FVector(0,0,-Gap));
    BodyMesh->SetRelativeLocation(BodyMesh->GetRelativeLocation()-AppliedFeralFloorOffset+Offset);
    AppliedFeralFloorOffset = Offset;
}

void AMutant3::AlignVisual()
{
    if (!VisualMesh) return;
    GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    const auto& Skeleton = VisualMesh->GetRefSkeleton();
    const int32 Head = Skeleton.FindBoneIndex(TEXT("Head"));
    const int32 Front = Skeleton.FindBoneIndex(TEXT("headfront"));
    if (Head != INDEX_NONE && Front != INDEX_NONE)
    {
        auto Position = [&Skeleton](int32 Bone)
        {
            FTransform Transform = Skeleton.GetRefBonePose()[Bone];
            for (int32 Parent = Skeleton.GetParentIndex(Bone); Parent != INDEX_NONE; Parent = Skeleton.GetParentIndex(Parent))
                Transform = Transform * Skeleton.GetRefBonePose()[Parent];
            return Transform.GetLocation();
        };
        const FVector Forward = (Position(Front) - Position(Head)).GetSafeNormal2D();
        if (!Forward.IsNearlyZero()) GetMesh()->SetRelativeRotation(FRotator(0, -Forward.Rotation().Yaw, 0));
    }
    const auto Bounds = VisualMesh->GetBounds();
    GetMesh()->SetRelativeLocation(FVector(0, 0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - (Bounds.Origin.Z - Bounds.BoxExtent.Z)));
    AppliedFeralFloorOffset = FVector::ZeroVector;
}

void AMutant3::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    AlignVisual();
}

UFatZombieAnimInstance* AMutant3::GetBlendedAnimation()
{
    if (!Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    return Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
}

void AMutant3::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    // State and the action record can arrive in either RepNotify order.
    if (!HasAuthority() && State == ENurseState::Attack && NetworkFeral.Phase != EMutant3FeralPhase::None)
    { PresentNetworkFeralPhase(); return; }
    if (State != ENurseState::Attack)
    {
        PresentedNetworkFeralPhase = EMutant3FeralPhase::None;
        PresentedNetworkFeralStartedAt = -1.;
    }
    if (bLoop)
    {
        if (State == ENurseState::Chase) SetWalkAnimationRate(1.f);
        else TransitionFeralLocomotion(Clip, 1.f, .24f);
        return;
    }
    if (auto* Animation = GetBlendedAnimation())
        Animation->TransitionTo(Clip, bLoop, !bLoop, AnimationBlendSeconds);
}

void AMutant3::TransitionFeralLocomotion(UAnimSequence* Clip, float PlayRate, float BlendSeconds)
{
    auto* Animation = GetBlendedAnimation();
    if (!Animation || !Clip) return;
    if (Animation->ActiveClip == Clip && Animation->bLooping)
    {
        // Recovery already plays idle. A state-only change must not restart
        // its pose snapshot, gait phase, or playback-rate interpolation.
        Animation->SetLocomotionRate(PlayRate);
        return;
    }
    FMonsterClipTransition Settings;
    Settings.InitialPlayRate = PlayRate;
    Settings.bContinueOutgoingLoop = true;
    const UAnimSequence* Previous = Animation->ActiveClip;
    // V2 run contains three strides, sprint contains two. Normalizing by the
    // whole clip duration does not align feet; use their sampled gait map.
    const bool bRunToSprint = Previous == RunningClip && Clip == FastRunClip;
    const bool bSprintToRun = Previous == FastRunClip && Clip == RunningClip;
    if ((bRunToSprint || bSprintToRun) && Previous &&
        Previous->GetPathName().StartsWith(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/")) &&
        Clip->GetPathName().StartsWith(TEXT("/Game/Monsters/Mutant3Meshy/KhaimeraV2/")))
    {
        const int32 RawFrame = FMath::Max(0, FMath::RoundToInt(Animation->ClipTime * 60.f));
        if (bRunToSprint)
            Settings.StartTime = Mutant3GaitPhases::RunToSprint[RawFrame % UE_ARRAY_COUNT(Mutant3GaitPhases::RunToSprint)] / 60.f;
        else
            Settings.StartTime = Mutant3GaitPhases::SprintToRun[RawFrame % UE_ARRAY_COUNT(Mutant3GaitPhases::SprintToRun)] / 60.f;
    }
    Animation->TransitionTo(Clip, true, false, BlendSeconds, Settings);
}

void AMutant3::SetAttackAnimationTime(float Seconds)
{
    if (auto* Animation = GetBlendedAnimation()) Animation->SetCombatTime(Seconds);
}

void AMutant3::SetWalkAnimationRate(float Rate)
{
    if (auto* Animation = GetBlendedAnimation())
    {
        const float Speed = GetVelocity().Size2D();
        // Chase is an AI intent, not proof of movement. Blocked/arrived actors
        // idle at normal speed instead of playing the run at 5% speed.
        const float IdleThreshold = Animation->ActiveClip == IdleClip ? 65.f : 35.f;
        if (IdleClip && Speed < IdleThreshold)
        {
            TransitionFeralLocomotion(IdleClip, 1.f, AnimationBlendSeconds);
            return;
        }
        // Hysteresis keeps threshold crossings from restarting the transition.
        const float FastThreshold = Animation->ActiveClip == FastRunClip ? 420.f : 460.f;
        const float RunThreshold = Animation->ActiveClip == RunningClip ? 135.f : 170.f;
        UAnimSequence* Selected = WalkClip;
        float ReferenceSpeed = AnimationWalkSpeed;
        if (FastRunClip && Speed >= FastThreshold) { Selected = FastRunClip; ReferenceSpeed = AnimationFastRunSpeed; }
        else if (RunningClip && Speed >= RunThreshold) { Selected = RunningClip; ReferenceSpeed = AnimationRunSpeed; }
        TransitionFeralLocomotion(Selected,
            FMath::Clamp(Speed / FMath::Max(1.f, ReferenceSpeed), .35f, 1.6f), AnimationBlendSeconds);
    }
}

float AMutant3::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
    IncomingHitDirection = -GetActorForwardVector();
    if (Event.IsOfType(FPointDamageEvent::ClassID)) IncomingHitDirection = static_cast<const FPointDamageEvent&>(Event).ShotDirection;
    else if (Causer) IncomingHitDirection = GetActorLocation() - Causer->GetActorLocation();
    return Super::TakeDamage(Damage, Event, EventInstigator, Causer);
}

void AMutant3::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    PresentedNetworkFeralPhase = EMutant3FeralPhase::None;
    PresentedNetworkFeralStartedAt = -1.;
    CancelFeralAction();
    if (auto* Animation = GetBlendedAnimation())
        Animation->BeginHitReaction(Clip, Combat->IsParryReaction() ? Combat->GetParryDirection() : IncomingHitDirection, Combat->IsParryReaction(), .07f);
}

void AMutant3::SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining)
{
    const float ReactionElapsed = Combat->IsParryReaction() ? FMath::Max(0.f, Elapsed - .1f) : Elapsed;
    if (auto* Animation = GetBlendedAnimation()) Animation->SetHitReactionTime(ReactionElapsed, Remaining);
}

UAnimSequence* AMutant3::ResolveDeathClip() const
{
    TArray<UAnimSequence*, TInlineAllocator<4>> Pool;
    for (const TObjectPtr<UAnimSequence>& Candidate : DeathClips)
        if (Candidate) Pool.Add(Candidate.Get());
    if (DeathClip && !Pool.Contains(DeathClip.Get()))
        return DeathClip.Get();
    if (!Pool.IsEmpty())
        return Pool[DeathClipVariant % Pool.Num()];
    return DeathClip.Get();
}

void AMutant3::StartDeathPresentation()
{
    PresentedNetworkFeralPhase = EMutant3FeralPhase::None;
    PresentedNetworkFeralStartedAt = -1.;
    CancelFeralAction();
    GetWorldTimerManager().ClearTimer(DeathRagdollTimer);
    if (bRagdollActive) return;
    GetMesh()->SetSimulatePhysics(false);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    ActiveDeathClip = ResolveDeathClip();
    if (ActiveDeathClip)
        if (auto* Animation = GetBlendedAnimation()) Animation->TransitionTo(ActiveDeathClip, false, false, AnimationBlendSeconds);
    if (!bDeathRagdoll) return;
    const float Delay = ActiveDeathClip ? ActiveDeathClip->GetPlayLength() * MonsterCombatTuning::DeathAnimationFraction : 0.f;
    if (Delay > 0.f) GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::StartDeathRagdoll, Delay, false);
    else StartDeathRagdoll();
}

void AMutant3::StartDeathRagdoll()
{
    if (State != ENurseState::Dead || bRagdollActive) return;
    auto* BodyMesh = GetMesh();
    const auto* Physics = BodyMesh->GetPhysicsAsset();
    if (!Physics || Physics->FindBodyIndex(TEXT("Mutant3Root")) == INDEX_NONE || Physics->ConstraintSetup.IsEmpty())
    {
        UE_LOG(LogTemp, Error, TEXT("MUTANT3_RAGDOLL_ASSET_MISSING %s"), *GetName());
        return;
    }
    UAnimSequence* ChosenDeath = ActiveDeathClip ? ActiveDeathClip.Get() : ResolveDeathClip();
    if (ChosenDeath)
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->HoldClipAtTime(ChosenDeath->GetPlayLength() * MonsterCombatTuning::DeathAnimationFraction);
            BodyMesh->TickAnimation(0.f, false);
        }
    BodyMesh->RefreshBoneTransforms();
    // Knockdown owns authoritative corpse physics; remote clients run a bounded
    // local cosmetic ragdoll so they never freeze at the 60% handoff pose.
    if (HasAuthority() && Knockdown)
    {
        Knockdown->StartDeath(ChosenDeath, ChosenDeath ? ChosenDeath->GetPlayLength() * MonsterCombatTuning::DeathAnimationFraction : 0.f);
        bRagdollActive = BodyMesh->IsSimulatingPhysics();
        return;
    }
    BodyMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    BodyMesh->SetCollisionProfileName(TEXT("Ragdoll"));
    BodyMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    BodyMesh->UpdateKinematicBonesToAnim(BodyMesh->GetComponentSpaceTransforms(),
        ETeleportType::TeleportPhysics, false, EAllowKinematicDeferral::DisallowDeferral);
    MonsterRagdollPhysics::AlignContainerRoot(BodyMesh, TEXT("Hips"));
    MonsterRagdollPhysics::RelaxJointDrives(BodyMesh);
    BodyMesh->bPauseAnims = true;
    BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    BodyMesh->SetAllBodiesSimulatePhysics(true);
    BodyMesh->SetSimulatePhysics(true);
    BodyMesh->SetAllPhysicsLinearVelocity(FVector::ZeroVector);
    BodyMesh->SetAllPhysicsAngularVelocityInRadians(FVector::ZeroVector);
    BodyMesh->WakeAllRigidBodies();
    if (!ChosenDeath) BodyMesh->AddImpulse(IncomingHitDirection.GetSafeNormal2D()*90.f, TEXT("Hips"), true);
    bRagdollActive = BodyMesh->IsSimulatingPhysics();
    if (bRagdollActive)
        GetWorldTimerManager().SetTimer(DeathRagdollTimer, this, &ThisClass::FreezeDeathRagdoll, 4.f, false);
}

void AMutant3::FreezeDeathRagdoll()
{
    if (State != ENurseState::Dead || !bRagdollActive) return;
    auto* BodyMesh = GetMesh();
    if (!BodyMesh) return;
    BodyMesh->PutAllRigidBodiesToSleep();
    BodyMesh->SetSimulatePhysics(false);
    BodyMesh->SetAllBodiesSimulatePhysics(false);
    BodyMesh->SetAllBodiesPhysicsBlendWeight(0.f);
    GetCharacterMovement()->DisableMovement();
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    MonsterRagdollPhysics::RetireCorpseTicks(BodyMesh);
}

void AMutant3::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(DeathRagdollTimer);
    GetWorldTimerManager().ClearTimer(SurfaceStreamingTimer);
    // The same four textures are shared by nearby mutants. Let our short
    // request expire rather than cancel another instance's residency request.
    SurfaceStreamingTextures.Reset();
    Super::EndPlay(Reason);
}
