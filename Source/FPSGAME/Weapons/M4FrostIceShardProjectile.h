#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "M4FrostIceShardProjectile.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FM4FrostIceShardNetFlight
{
    GENERATED_BODY()
    UPROPERTY() FVector_NetQuantize Origin = FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantizeNormal Direction = FVector::ForwardVector;
    UPROPERTY() FVector_NetQuantize ImpactPoint = FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantizeNormal ImpactNormal = FVector::UpVector;
    UPROPERTY() float Speed = 5600.f;
    UPROPERTY() float Range = 12000.f;
    UPROPERTY() double StartedAt = 0.;
    UPROPERTY() double FinishedAt = -1.;
    UPROPERTY() bool bHitEnemy = false;
    UPROPERTY() bool bSurfaceHit = false;
};

struct FM4FrostIceSplinterState
{
    FVector Position = FVector::ZeroVector;
    FVector Velocity = FVector::ZeroVector;
    FRotator Rotation = FRotator::ZeroRotator;
    FRotator SpinRate = FRotator::ZeroRotator;
    FVector BaseScale = FVector(0.3f);
    float Lifetime = 1.2f;
    int32 Bounces = 0;
};

struct FM4FrostEmbeddedSpikeState
{
    FVector Location = FVector::ZeroVector;
    FRotator Rotation = FRotator::ZeroRotator;
    FVector TargetScale = FVector(0.55f);
};

struct FM4FrostMistPuffState
{
    FVector Position = FVector::ZeroVector;
    FVector Velocity = FVector::ZeroVector;
    float Roll = 0.f;
    float StartSize = 0.35f;
    float EndSize = 1.35f;
    float Lifetime = 1.0f;
    float PhaseAndFlip = 0.15f;
};

/**
 * Client-only transient glacial shatter effect spawned on both Listen-Server Host and Dedicated-Server
 * remote clients (ZERO spawns/components/lights on Dedicated Server). Decoupled from projectile lifetime
 * so rich 18-piece ricocheting crystal shatter, radial frost shockwave, 4-plume freezing vapor, and
 * 2.45 s hard-surface embedded crystal spike clusters finish smoothly even after server cleanup.
 */
UCLASS(NotBlueprintable, Transient)
class FPSGAME_API AM4FrostIceShatterEffect : public AActor
{
    GENERATED_BODY()

public:
    AM4FrostIceShatterEffect();

    void InitializeShatter(const FVector& InImpactPoint, const FVector& InImpactNormal,
        const FVector& InFlightDir, bool bInEnemyImpact, bool bInSurfaceHit);

    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;

private:
    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> ShatterDebrisISM;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> EmbeddedSpikesISM;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> BurstRingPrimary;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> BurstRingSecondary;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> VaporISM;
    UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DebrisMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> EmbeddedMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BurstMID1;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BurstMID2;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> VaporMID;

    TArray<FM4FrostIceSplinterState> Debris;
    TArray<FM4FrostEmbeddedSpikeState> EmbeddedSpikes;
    TArray<FM4FrostMistPuffState> MistPuffs;

    FVector ImpactOrigin = FVector::ZeroVector;
    FVector SurfaceNormal = FVector::UpVector;
    bool bEnemyHit = false;
    bool bHardSurface = false;
    bool bActive = false;
    float Age = 0.f;
    float TotalDuration = 1.45f;
};

/**
 * M4A1 Legendary "霜穹秘仪枪身系统" (Frost Arcane) 10% on-shot sculpted Ice Shard projectile.
 * - Server-authoritative sweep, 300% pure physical damage resolution (with M4A1 armor pen & crit),
 *   and 5 stacks of Chill (寒冷) on live enemy impact.
 * - Replicates compact launch/impact state to all clients for deterministic zero-jitter flight,
 *   vivid icy-blue fluorescent crystal glow, 360-degree volumetric ballistic trajectory wake, and
 *   high-impact crystal shatter + hard-surface embedded spike cluster VFX on impact.
 * - Dedicated Server runs zero visual components, zero MIDs, zero lights, and zero audio.
 */
UCLASS(NotBlueprintable, Transient)
class FPSGAME_API AM4FrostIceShardProjectile : public AActor
{
    GENERATED_BODY()

public:
    AM4FrostIceShardProjectile();

    void Launch(const FVector& Origin, const FVector& Direction, float SpeedCM, float RangeCM,
        float Damage, const FColdSteelSkillShot& Snapshot);

    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;

private:
    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> ShardMesh;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> TrailMesh;
    UPROPERTY() TObjectPtr<UPointLightComponent> GlowLight;

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShardMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> TrailMID;

    UPROPERTY(ReplicatedUsing = OnRep_Flight)
    FM4FrostIceShardNetFlight NetFlight;

    UFUNCTION()
    void OnRep_Flight();

    double ServerClock() const;
    void InitClientVisuals();
    void ApplyFlightVisualTransform(const FVector& HeadLocation, float TraveledCM);
    void AdvanceAuthority(float StepDistanceCM);
    void FinishFlight(const FVector& HitPoint, const FVector& HitNormal, bool bEnemyImpact, bool bSurfaceImpact);
    void BeginClientImpactEffect(const FVector& HitPoint, const FVector& HitNormal, bool bEnemyImpact, bool bSurfaceImpact);
    void TickClientTrailFade(float DeltaSeconds);

    FColdSteelSkillShot ShardShot;
    FVector CurrentLocation = FVector::ZeroVector;
    FVector FlightDirection = FVector::ForwardVector;
    float ShardDamage = 0.f;
    float TraveledCM = 0.f;
    float MaxRangeCM = 12000.f;
    float SpeedCM = 5600.f;
    float FlightAge = 0.f;
    float ImpactAge = 0.f;
    float SpinAngleDeg = 0.f;
    bool bInitialized = false;
    bool bVisualsReady = false;
    bool bFinished = false;
    bool bImpactFxStarted = false;

    FVector CachedImpactPoint = FVector::ZeroVector;
    FVector CachedImpactNormal = FVector::UpVector;
    bool bCachedEnemyImpact = false;
    bool bCachedSurfaceImpact = false;
};
