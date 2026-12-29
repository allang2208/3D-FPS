#pragma once

#include "CoreMinimal.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "MonsterCharacterMovementComponent.generated.h"

/** Shares swept step collision with the player; smooths the existing monster mesh in place. */
UCLASS()
class FPSGAME_API UMonsterCharacterMovementComponent : public UFPSCharacterMovementComponent
{
    GENERATED_BODY()
public:
    UMonsterCharacterMovementComponent();
    virtual float GetMaxSpeed() const override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void OnTeleported() override;
    virtual bool IsWalkable(const FHitResult& Hit) const override;
    virtual void MoveAlongFloor(const FVector& InVelocity, float DeltaSeconds, FStepDownResult* OutStepDownResult = nullptr) override;
    /** Refresh from a live attack approach, not from a last-known point or a return path. */
    void SetPursuitStop(APawn* VisibleTarget, float Acceptance);
    /** Only authored attack movement opts in. Pin placement and knockback remain separate. */
    static void GuardTravel(ACharacter* Character, float Seconds, bool bAirborne = false);
    /** Native capsule support for bodies spanning several stair treads. Reapply after BP defaults. */
    void ConfigureWideBodyStairs(float NavigationRadius, float NavigationHeight);
    float GetMeshStairOffset() const { return MeshStairOffset; }

private:
    virtual bool MoveUpdatedComponentImpl(const FVector& Delta, const FQuat& Rotation, bool bSweep,
        FHitResult* OutHit, ETeleportType Teleport) override;
    double GuardUntil = -1.;
    bool bGuardOnlyFlight = false;
    bool CanOffsetMesh() const;
    void ApplyMeshOffset(float Offset);
    void RefreshFloorReference();
    float MeshStairOffset = 0.f;
    FVector AppliedRelativeOffset = FVector::ZeroVector;
    double FrameFloorZ = 0;
    bool bHaveFrameFloor = false;
    TWeakObjectPtr<APawn> PursuitPlayer;
    double PursuitUntil = -1.;
    float PursuitStopCm = 0.f;
    FVector BrakeApproach(const FVector& Proposed, float Dt) const;
};
