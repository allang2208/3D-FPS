#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "../../Skills/ShieldThrowTypes.h"
#include "AvengerShieldProjectile.generated.h"

class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UOffhandShieldComponent;
class USceneComponent;
class UStaticMeshComponent;

UENUM()
enum class EAvengerShieldFlightState : uint8
{
    Outbound = 0,
    Ricochet,
    PingPongOut,
    PingPongReturn,
    Returning,
};

/**
 * Replicated constant-speed spinning Avenger's Shield projectile (复仇飞盾) with full 8-node specialization support.
 *
 * Uses strap-hidden SM_WoodenBuckler_Thrown so zero rear forearm strap dangles during flight.
 * Flight guarantees:
 *  - Strictly constant flight speed (Cast.FlightSpeedCMPerSec, base 2200 cm/s, boosted by 疾旋远投) across Outbound,
 *    Wall-Bank, Multi-Target Ricochet (2 -> 5/6 targets), Core B Lone Ping-Pong, and Boomerang Return.
 *  - Returning flight strictly ignores ALL collision volumes (NoCollision, ECR_Ignore, TeleportPhysics, FellOutOfWorld
 *    override, anti-orbit & teleport catch-up) so the shield can never get stuck or fail to return to hand.
 *  - Supports all 8 specializations: 连环弹射, 递进震裂, 核心A 裁决震环, 归盾铁护, 单手协战, 疾旋远投, 回旋涌流, 核心B 多重弹射.
 */
UCLASS()
class FPSGAME_API AAvengerShieldProjectile : public AActor
{
    GENERATED_BODY()
public:
    AAvengerShieldProjectile();

    void InitializeThrow(AFPSGAMECharacter* InOwner, UColdSteelStatusModel* InProfile,
        const FShieldThrowCast& InCast, const FTransform& InSpawnWorldTransform,
        const FVector& InLaunchDirection, const FString& InShieldMeshOverride = FString());

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void Tick(float DeltaTime) override;
    virtual void Destroyed() override;
    virtual void FellOutOfWorld(const class UDamageType& dmgType) override;
    void CancelSilently();

    EAvengerShieldFlightState GetFlightState() const { return FlightState; }
    int32 GetTargetsHit() const { return TargetsHit; }
    int32 GetKills() const { return Kills; }

private:
    UFUNCTION() void OnRep_VisualShield();
    void ConfigureVisualMesh(const FString& MeshPathOverride);
    void TickAuthorityFlight(float DeltaTime);
    void TickVisualSpin(float DeltaTime);

    AActor* FindNextRicochetTarget(const FVector& SearchOrigin, float SearchRadiusCM,
        const AActor* ExcludeTarget = nullptr, const AActor* DeferTarget = nullptr) const;
    void BeginRicochet(AActor* Target, const FVector& Origin);
    bool FindNearbyHardSurfaceBounce(const FVector& ImpactOrigin, const AActor* LastTarget,
        FVector& OutBouncePoint, FVector& OutBounceNormal) const;
    bool ApplyAuthoritativeEnemyHit(AActor* Target, const FVector& HitPoint, const FVector& HitDir,
        float DamageScale = 1.f, float ToughnessOverride = -1.f, float StunOverride = -1.f,
        bool bAllowRepeatTarget = false, bool bIsReturnSweep = false);
    void ApplyReturnSweepHits(const FVector& SegStart, const FVector& SegEnd);
    void RecordContact(bool bTrainingTarget, bool bRepeat, bool bDirectKill);
    void TriggerJudgmentVortex(const FVector& ImpactOrigin);
    bool TryStartSurfaceRebound(AActor* LastTarget, const FVector& ImpactOrigin);
    void AdvanceAfterEnemyHit(AActor* JustHitTarget, const FVector& ImpactOrigin);
    void HandleHardSurfaceBank(const FHitResult& WallHit, const FVector& TravelDir);
    void EnterReturning();
    void CompleteReturnToHand();
    FTransform ResolveOwnerCatchTransform() const;

    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> DiscMesh;

    UPROPERTY(Replicated) TWeakObjectPtr<AFPSGAMECharacter> OwnerPawn;
    UPROPERTY(Replicated) uint8 ReplicatedState = 0;
    UPROPERTY(ReplicatedUsing=OnRep_VisualShield) FString ReplicatedShieldDefinition;
    UPROPERTY(ReplicatedUsing=OnRep_VisualShield) FString ReplicatedShieldPartsJson;
    UPROPERTY(ReplicatedUsing=OnRep_VisualShield) FString ReplicatedMeshOverride;

    TWeakObjectPtr<UColdSteelStatusModel> Profile;
    FShieldThrowCast CastSnapshot;
    EAvengerShieldFlightState FlightState = EAvengerShieldFlightState::Outbound;

    FVector TravelDir = FVector::ForwardVector;
    FQuat BaseDiscQuat = FQuat::Identity;
    FQuat LaunchWorldQuat = FQuat::Identity;
    float SpinAngleDeg = 0.f;
    float FlightElapsed = 0.f;
    float RicochetLegElapsed = 0.f;
    float ReturnElapsed = 0.f;
    float OutboundTraveledCM = 0.f;
    float LastStepSpeed = 2200.f;

    TWeakObjectPtr<AActor> CurrentTarget;
    TWeakObjectPtr<AActor> LostTarget;
    TWeakObjectPtr<AActor> LastHitTarget;
    TWeakObjectPtr<AActor> PingPongTarget;
    FVector RicochetOrigin = FVector::ZeroVector;
    FVector PingPongApex = FVector::ZeroVector;
    FVector SurfaceBounceNormal = FVector::UpVector;
    FVector LastSurfaceBouncePoint = FVector::ZeroVector;
    FVector LastEnemyHitPoint = FVector::ZeroVector;
    TSet<TWeakObjectPtr<AActor>> HitActors;
    TSet<TWeakObjectPtr<AActor>> ReturnHitActors;
    TMap<TWeakObjectPtr<AActor>, int32> TargetHitCounts;
    int32 EscalateStacks = 0;
    int32 TargetsHit = 0;
    int32 TrainingHits = 0;
    int32 Kills = 0;
    float RefluxKillWeight = 0.f;
    int32 SurfaceBounceIndex = 0;
    bool bUsedWallBank = false;
    bool bOpenedWithWallBank = false;
    bool bVortexDetonated = false;
    bool bHasLastSurfaceBounce = false;
    bool bCatchSignaled = false;
    bool bReturnCompleted = false;
    bool bModularVisualApplied = false;
};
