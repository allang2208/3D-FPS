#pragma once
#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "PKMBipodComponent.generated.h"

class USkeletalMeshComponent;

namespace PKMBipodAssets
{
inline constexpr const TCHAR* Base = TEXT("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodBase");
inline constexpr const TCHAR* LegA = TEXT("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegA");
inline constexpr const TCHAR* LegB = TEXT("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegB");
}

/** Unified QJB-201 articulated bipod: original open legs-down posture across all 6 LMG/Sniper
 *  platforms with 240 Hz dual-DOF damped swing, cover-seat bounce, recoil micro-shudder & physical jitter. */
UCLASS()
class FPSGAME_API UPKMBipodComponent : public UStaticMeshComponent
{
    GENERATED_BODY()
public:
    UPKMBipodComponent();
    bool Configure(USkeletalMeshComponent* Rifle, bool Enabled, bool bM24AdvancedAction = false);
    FVector GetHingeWorld() const;
    FVector GetRestPivotWorld(int32 Leg) const;
    FVector GetRestFootWorld(int32 Leg) const;
    bool CanReachContacts(const FVector& A,const FVector& B,const FVector& MountDelta) const;
    void SetDeploymentContacts(const FVector& A,const FVector& B,float Weight);
    // Unified QJB-201 deployment state (Phase 0=carried free-hanging legs-down, 1=braced on cover).
    void SetDeploymentState(float Phase, bool bDeploying, bool bSeated);
    // Firing recoil & structural micro-shudder impulse (active both stowed and deployed).
    void AddShotImpulse(float Strength = 1.f);
    // Mechanical stop / jump-landing / deploy-seat impact jitter impulse.
    void AddImpactImpulse(float Strength = 1.f, bool bVerticalLand = false);
    float GetDeployPhase() const { return DeployPhase; }
    float GetLegPitchDegrees(int32 Leg) const { return FMath::RadiansToDegrees(Pitch[FMath::Clamp(Leg, 0, 1)]); }
    float GetLegSplayDegrees(int32 Leg) const { return FMath::RadiansToDegrees(Splay[FMath::Clamp(Leg, 0, 1)]); }
    // Legacy compatibility shims routed cleanly into unified QJB-201 kinematics.
    void SetM24DeploymentTime(float Seconds);
    void SetM249DeploymentWeight(float Weight);
    void SetLegsFrozen(bool bFrozen);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;
private:
    friend struct FM24BipodValidation;
    void ResetMotion();
    void ApplyAngle();
    static float OpenCurveForPhase(float Phase);
    TWeakObjectPtr<USkeletalMeshComponent> Weapon;
    double LastTime = -1.;
    bool bLegsFrozen = false;
    float DeployPhase = 0.f;
    bool bDeployingState = false;
    bool bSeatedState = false;
    FVector LastPosition = FVector::ZeroVector, LastVelocity = FVector::ZeroVector;
    FVector LastSpin = FVector::ZeroVector, Acceleration = FVector::ZeroVector, SpinAcceleration = FVector::ZeroVector;
    FQuat LastRotation = FQuat::Identity;
    // Dual-DOF per-leg spring state (Pitch=0 deployed / +86 deg folded; Splay=0 deployed / +24 deg tucked).
    float Pitch[2] = {}, PitchVel[2] = {};
    float Splay[2] = {}, SplayVel[2] = {};
    // Deviation from current target pitch (kept synced for diagnostics/regression checks).
    float Angles[2] = {}, AngularSpeeds[2] = {};
    uint32 ImpulseSalt = 1u;
    FVector ContactPoints[2]={FVector::ZeroVector,FVector::ZeroVector};
    float ContactWeight=0.f;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FirstLeg;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SecondLeg;
};
