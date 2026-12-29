#include "MonsterCharacterMovementComponent.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterMeleeSpacing.h"
#include "MonsterTargeting.h"
#include "UnknownHumanoid.h"
#include "../Movement/EntityBodyContact.h"
#include "Engine/World.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"

UMonsterCharacterMovementComponent::UMonsterCharacterMovementComponent()
{
    MaxStepHeight = 40.f;
    StairVisualSpeed = 160.f;
    // Use native planar support sweeps for stairs. The tread-height check below
    // also guards early corner perching by broad capsules.
    bUseFlatBaseForFloorChecks = true;
    GetNavAgentPropertiesRef().AgentStepHeight = MaxStepHeight;
}

float UMonsterCharacterMovementComponent::GetMaxSpeed() const
{
    const auto* AI = CharacterOwner ? Cast<AMonsterAIController>(CharacterOwner->GetController()) : nullptr;
    // Layer onto the current species/status speed; never overwrite or cache MaxWalkSpeed.
    return Super::GetMaxSpeed() * (AI ? AI->IdleMovementScale() : 1.f);
}

bool UMonsterCharacterMovementComponent::IsWalkable(const FHitResult& Hit) const
{
    if (!Super::IsWalkable(Hit)) return false;
    // Do not let a broad capsule's rounded edge treat a higher flat tread as a ramp.
    // The reference predates FindFloor, which mutates CurrentFloor while testing.
    return !(IsMovingOnGround() && bHaveFrameFloor && Hit.ImpactNormal.Z > .999f &&
        Hit.ImpactPoint.Z - FrameFloorZ > MaxStepHeight + .1f);
}

void UMonsterCharacterMovementComponent::ConfigureWideBodyStairs(float NavigationRadius, float NavigationHeight)
{
    MaxStepHeight = 40.f;
    // A full-radius flat box can intersect several higher risers before the
    // broad capsule reaches them, leaving only a line floor below its centre.
    // Use UE's capsule support; IsWalkable still rejects an over-height tread,
    // and StepUp retains swept clearance, edge tolerance and failed-move rollback.
    bUseFlatBaseForFloorChecks = false;
    SetUpdateNavAgentWithOwnersCollisions(false);
    auto& Agent = GetNavAgentPropertiesRef();
    Agent.AgentRadius = NavigationRadius;
    Agent.AgentHeight = NavigationHeight;
    Agent.AgentStepHeight = MaxStepHeight;
}

void UMonsterCharacterMovementComponent::RefreshFloorReference()
{
    bHaveFrameFloor = IsMovingOnGround() && CurrentFloor.IsWalkableFloor() && UpdatedComponent && CharacterOwner;
    if (bHaveFrameFloor)
    {
        // SetFromLineTrace retains the rejected sweep's ImpactPoint.
        FrameFloorZ = CurrentFloor.bLineTrace ? UpdatedComponent->GetComponentLocation().Z -
            CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - CurrentFloor.LineDist :
            CurrentFloor.HitResult.ImpactPoint.Z;
    }
}

void UMonsterCharacterMovementComponent::GuardTravel(ACharacter* Character, float Seconds, bool bAirborne)
{
    if (auto* Move = Cast<UMonsterCharacterMovementComponent>(Character->GetCharacterMovement()))
    {
        Move->GuardUntil = Character->GetWorld()->GetTimeSeconds() + Seconds;
        Move->bGuardOnlyFlight = bAirborne;
    }
}

bool UMonsterCharacterMovementComponent::MoveUpdatedComponentImpl(const FVector& Delta, const FQuat& Rotation,
    bool bSweep, FHitResult* OutHit, ETeleportType Teleport)
{
    // Apply at the swept substep, including steered and root-motion corrections,
    // after launch velocity is integrated. Preserve gravity, steps and rotation.
    if (GuardUntil >= 0. && bSweep && Teleport == ETeleportType::None && CharacterOwner &&
        CharacterOwner->HasAuthority() && Delta.SizeSquared2D() > UE_SMALL_NUMBER)
    {
        if (GetWorld()->GetTimeSeconds() > GuardUntil)
            GuardUntil = -1.;
        else if (bGuardOnlyFlight ? IsFalling() : IsMovingOnGround())
        {
            const auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>();
            if (Contacts)
                return Super::MoveUpdatedComponentImpl(Contacts->LimitAttackStep(CharacterOwner, Delta),
                    Rotation, true, OutHit, Teleport);
        }
    }
    return Super::MoveUpdatedComponentImpl(Delta, Rotation, bSweep, OutHit, Teleport);
}

void UMonsterCharacterMovementComponent::SetPursuitStop(APawn* VisibleTarget, float Acceptance)
{
    // The path may persist after an observer aborts. Expire its brake too.
    if (!IsValid(VisibleTarget) || !VisibleTarget->IsPlayerControlled() || Acceptance <= 85.f ||
        MonsterTargeting::ContactBody(VisibleTarget) != VisibleTarget)
    {
        PursuitPlayer.Reset();
        return;
    }
    PursuitPlayer = VisibleTarget;
    PursuitStopCm = Acceptance;
    PursuitUntil = GetWorld()->GetTimeSeconds() + .16;
}

FVector UMonsterCharacterMovementComponent::BrakeApproach(const FVector& Proposed, float Dt) const
{
    const APawn* Player = PursuitPlayer.Get();
    if (!Player || !CharacterOwner || !CharacterOwner->HasAuthority() || !IsMovingOnGround() ||
        Dt < MIN_TICK_TIME || GetWorld()->GetTimeSeconds() > PursuitUntil || Proposed.IsNearlyZero()) return Proposed;
    const FVector Gap = Player->GetActorLocation() - CharacterOwner->GetActorLocation();
    if (Gap.SizeSquared2D() > FMath::Square(PursuitStopCm+220.f) ||
        FMath::Abs(Player->GetNavAgentLocation().Z - CharacterOwner->GetNavAgentLocation().Z)>145.) return Proposed;
    const FVector Toward = Gap.GetSafeNormal2D();
    const double Closing = FVector::DotProduct(Proposed,Toward);
    if (Closing <= 0.) return Proposed;
    const auto* AI = Cast<AMonsterAIController>(CharacterOwner->GetController());
    const auto* Combat = AI ? AI->Combat() : nullptr;
    if (!Combat || !AI->bDecisionEnabled || AI->IsReturningHome()) return Proposed;
    if (Combat->IsBusy())
    {
        // A mobile sword swing still uses path movement. Other authored
        // actions own their travel and apply their own step constraints.
        const auto* Humanoid=Cast<AUnknownHumanoid>(CharacterOwner);
        if (!Humanoid || !Humanoid->CanPursueDuringSwing(Player)) return Proposed;
    }
    const auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    if (!Contacts || !Contacts->IsEntityRegistered(CharacterOwner) ||
        Contacts->AreMutuallyPassthrough(CharacterOwner,Player)) return Proposed;

    float Radius=0.f,HalfHeight=0.f;
    Player->GetSimpleCollisionCylinder(Radius,HalfHeight);
    const double Front = Contacts->GetEnvelopeExtentAlongDir(CharacterOwner,Toward);
    // Never stall on the wrong side of an attack trigger. Only reduce the
    // inward component, leaving steering, stairs, retreats and strafing intact.
    const double Stop = FMath::Min(double(PursuitStopCm)-1.,Front+Radius+MonsterMeleeSpacing::ApproachGap);
    const double Room = FMath::Max(0.,Gap.Size2D()-Stop);
    const double Decel = FMath::Max(1200.,double(BrakingDecelerationWalking));
    const double Limit = FMath::Min(Room/Dt,FMath::Max(95.,FMath::Sqrt(2.*Decel*Room)));
    return Proposed - Toward * FMath::Max(0.,Closing-Limit);
}

void UMonsterCharacterMovementComponent::MoveAlongFloor(const FVector& InVelocity, float DeltaSeconds,
    FStepDownResult* OutStepDownResult)
{
    // PhysWalking may accept more than one step within a frame. The next
    // substep must compare against that accepted support, not the tick's first floor.
    RefreshFloorReference();
    Super::MoveAlongFloor(BrakeApproach(InVelocity,DeltaSeconds), DeltaSeconds, OutStepDownResult);
}

bool UMonsterCharacterMovementComponent::CanOffsetMesh() const
{
    const auto* Mesh = CharacterOwner ? CharacterOwner->GetMesh() : nullptr;
    // A detached/simulated corpse owns its world transform. Network proxies retain
    // the engine's network mesh smoothing; this presentation is for local simulation.
    return Mesh && Mesh->GetAttachParent() == UpdatedComponent &&
        !Mesh->IsSimulatingPhysics() && CharacterOwner->GetLocalRole() != ROLE_SimulatedProxy;
}

void UMonsterCharacterMovementComponent::ApplyMeshOffset(float Offset)
{
    auto* Mesh = CharacterOwner->GetMesh();
    const FVector Base = Mesh->GetRelativeLocation() - AppliedRelativeOffset;
    AppliedRelativeOffset = UpdatedComponent->GetComponentTransform().InverseTransformVector(FVector(0, 0, Offset));
    Mesh->SetRelativeLocation(Base + AppliedRelativeOffset);
    MeshStairOffset = Offset;
}

void UMonsterCharacterMovementComponent::TickComponent(float DeltaTime, ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    RefreshFloorReference();
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    // Freeze at the last visible pose on death; never pull a corpse back to its capsule.
    if (!CanOffsetMesh() || MovementMode == MOVE_None) return;

    float Offset = MeshStairOffset;
    if (IsMovingOnGround()) Offset -= GetFrameStairDisplacement();
    const float Speed = FMath::Max(StairVisualSpeed, float(Velocity.Size2D()) * StairSpeedToWalkSpeed);
    ApplyMeshOffset(FMath::FInterpConstantTo(Offset, 0.f, DeltaTime, Speed));
}

void UMonsterCharacterMovementComponent::OnTeleported()
{
    bHaveFrameFloor = false;
    Super::OnTeleported();
    if (CanOffsetMesh()) ApplyMeshOffset(0.f);
}
