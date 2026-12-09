#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BlueCrystalResearcherAttacks.generated.h"

class AController;
class APawn;
class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UParticleSystem;
class UPointLightComponent;
class USceneComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Client-only high-impact 360-degree radial sapphire crystal shatter & shrapnel explosion
 * triggered by ABlueCrystalResearcher::ResonancePulse:
 * - Expanding 3D cryo shockwave ring (FrostSurfaceMesh::BuildShockRing + M_AbsoluteZeroShockRing)
 *   layered over a jagged floor sapphire pulse (M_BlueCrystalSpider_Shockwave)
 * - 360-degree outward billowing cryo mist (NS_AbsoluteZeroBurstWave) + ground slam burst (NS_IceWallLanding)
 * - Multi-point magic icicle shatter bursts (hero center + 6 radial P_IceSpikeImpact + EmitColdImpact)
 * - Dual-batch single-ISM radial shard barrage:
 *     * 24 high-velocity velocity-aligned sapphire crystal spears shooting violently outward past RadiusCM * 1.5
 *     * 28 tumbling 3D ice/crystal splinters erupting outward with 1-bounce floor physics
 * - Shadow-free cryo detonation flash light + distance-scaled UIceWallLandingCameraShake
 * Zero cost on NM_DedicatedServer.
 */
UCLASS(Transient, NotBlueprintable)
class FPSGAME_API ABlueCrystalPulseBurstVFX : public AActor
{
    GENERATED_BODY()
public:
    ABlueCrystalPulseBurstVFX();
    void LaunchPulseBurst(const FVector& Origin, float RadiusCM, float ShakeScale = 1.15f);
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> GroundWaveRing;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> FlyingSpearsISM;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> TumblingSplintersISM;
    UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> ShockRing;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShockRingMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> GroundWaveMID;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> BurstWaveFX;

    struct FFlyingSpear
    {
        FVector Pos = FVector::ZeroVector;
        FVector Vel = FVector::ZeroVector;
        FVector BaseScale = FVector::OneVector;
        float Age = 0.f;
        float Life = 0.55f;
        int32 InstanceIndex = INDEX_NONE;
        bool bActive = true;
    };

    struct FTumblingSplinter
    {
        FVector Pos = FVector::ZeroVector;
        FVector Vel = FVector::ZeroVector;
        FRotator Rot = FRotator::ZeroRotator;
        FRotator AngVel = FRotator::ZeroRotator;
        FVector BaseScale = FVector::OneVector;
        float Age = 0.f;
        float Life = 1.05f;
        int32 InstanceIndex = INDEX_NONE;
        bool bBounced = false;
        bool bActive = true;
    };

    TArray<FFlyingSpear> Spears;
    TArray<FTumblingSplinter> Splinters;
    float BlastRadiusCM = 380.f;
    float FloorLocalZ = 3.f;
    float Elapsed = 0.f;
    float Duration = 1.85f;
    bool bLaunched = false;
    bool bSpearsDone = false;
    bool bSplintersDone = false;
};

/**
 * Fast low-arc sapphire crystal needle fired in a 3-shot staggered volley by ABlueCrystalResearcher:
 * - Flies tip-first (+X) at high speed (~1780 cm/s), ignoring allied monsters (zero friendly fire).
 * - Breaks/stops on solid player IceWalls and static cavern cover; deals direct UEnemyRangedDamage.
 * - Impact references magic IceSpike shatter VFX & SFX: EmitColdImpact + P_IceSpikeImpact +
 *   12 sapphire 3D AFPSIceSpikeFragments + S_IceImpact. Zero VFX/audio on NM_DedicatedServer.
 */
UCLASS()
class FPSGAME_API ABlueCrystalNeedleProjectile : public AActor
{
    GENERATED_BODY()
public:
    ABlueCrystalNeedleProjectile();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void Launch(
        APawn* Source,
        const FVector& InLaunchVelocity,
        float InDamage,
        float InGravityScale = 0.08f);

    static constexpr float CollisionRadius = 9.f;

private:
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalNeedle") TObjectPtr<USceneComponent> RootScene;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalNeedle") TObjectPtr<UStaticMeshComponent> NeedleMesh;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalNeedle") TObjectPtr<UStaticMesh> NeedleMeshAsset;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalNeedle") TObjectPtr<USoundBase> ImpactSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalNeedle") TObjectPtr<UParticleSystem> ImpactFX;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalNeedle") TObjectPtr<UStaticMesh> ShatterShardMesh;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalNeedle") TObjectPtr<UMaterialInterface> ShatterCrystalMaterial;

    UPROPERTY(Replicated) FVector_NetQuantize10 ReplicatedVelocity = FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantize ImpactPoint = FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal ImpactNormal = FVector::UpVector;
    UPROPERTY(Replicated) float GravityScale = 0.08f;
    UPROPERTY(Replicated) double BornAt = 0.0;
    UPROPERTY(Replicated) double ImpactAt = -1.0;
    UPROPERTY(Replicated) bool bImpacted = false;

    FVector SimVelocity = FVector::ZeroVector;
    TWeakObjectPtr<AController> DamageController;
    TWeakObjectPtr<AActor> DamageSource;
    float DamageAmount = 26.f;
    bool bImpactPresented = false;

    double Clock() const;
    static bool SweepFlight(
        UWorld* World,
        const AActor* Ignore,
        const AActor* Shooter,
        const FVector& Start,
        const FVector& End,
        FHitResult& OutHit);
    void ExecuteImpact(const FHitResult& Hit);
    void ExecuteTimeoutImpact();
    void Present(float DeltaSeconds);
};

/**
 * Delayed cavern-floor Absolute-Zero-inspired glacier-crystal vein eruption spawned in a cascading line
 * by ABlueCrystalResearcher (VeinErupt):
 * - Phase 1 (WarningSeconds): tactical ground warning ring + terrain-conforming Absolute Zero arcane frost sigil
 *   (M_AbsoluteZeroSigil) + inward-suction cold mist (NS_AbsoluteZeroInwardMist) pulling energy into the fracture.
 * - Phase 2 (Eruption): authoritative hostile-only AoE (zero friendly fire, cover & IceWall occluded, shatters IceWall,
 *   upward/radial knockback + 5s Slow debuff, zero Chill); clients violently erupt a 5-spire sculpted blue-crystal cluster
 *   (SM_AZ_GlacierSpire_01..03 + SM_AZ_IceFangCluster shaded with M_BlueCrystalSpider_Crystal sapphire quartz),
 *   terrain-conforming M_FrostSurfaceSheet, expanding 3D M_AbsoluteZeroShockRing, NS_IceWallLanding, P_IceSpikeImpact,
 *   18 tumbling sapphire SM_IceShard splinters, shadow-free flash light, UIceWallLandingCameraShake, and S_IceImpact SFX.
 * - Phase 3 (Hold -> Pre-Shatter Glow -> Explosive Shatter Collapse): zero-write static hold, pre-shatter emissive surge,
 *   violent 0.16s shatter collapse with P_IceSpikeImpact + S_IceImpact, then smooth ground frost melt.
 * Zero mesh/ring/VFX/audio cost on NM_DedicatedServer.
 */
UCLASS()
class FPSGAME_API ABlueCrystalVeinSpike : public AActor
{
    GENERATED_BODY()
public:
    ABlueCrystalVeinSpike();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void ArmVeinSpike(
        APawn* Source,
        const FVector& InGroundNormal,
        float InWarningSeconds,
        float InDamage,
        float InRadiusCM = 135.f,
        float InScale = 0.92f);

private:
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalVeinSpike") TObjectPtr<USceneComponent> RootScene;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalVeinSpike") TObjectPtr<UStaticMeshComponent> HeroSpireMesh;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalVeinSpike") TObjectPtr<UInstancedStaticMeshComponent> FangSpireISM;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalVeinSpike") TObjectPtr<UInstancedStaticMeshComponent> SplinterISM;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalVeinSpike") TObjectPtr<UDynamicMeshComponent> WarningRing;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalVeinSpike") TObjectPtr<UPointLightComponent> FlashLight;

    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> WindupSigil;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WindupSigilMID;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> InwardMistFX;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> FrostSurface;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FrostMID;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> ShockRing;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShockRingMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SpireMID;

    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalVeinSpike") TObjectPtr<UMaterialInterface> WarningRingMaterial;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalVeinSpike") TObjectPtr<USoundBase> EruptSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalVeinSpike") TObjectPtr<UParticleSystem> ShatterFX;

    UPROPERTY(Replicated) FVector_NetQuantizeNormal GroundNormal = FVector::UpVector;
    UPROPERTY(Replicated) float WarningSeconds = 0.72f;
    UPROPERTY(Replicated) float ImpactRadius = 135.f;
    UPROPERTY(Replicated) float VisualScale = 0.92f;
    UPROPERTY(Replicated) float RandomYaw = 0.f;
    UPROPERTY(Replicated) double ArmedAt = 0.0;
    UPROPERTY(Replicated) double EruptAt = -1.0;
    UPROPERTY(Replicated) bool bErupted = false;
    UPROPERTY(Replicated) bool bShatterDetonated = false;

    struct FFangSpec
    {
        FVector LocalOffset = FVector::ZeroVector;
        FQuat LocalRot = FQuat::Identity;
        FVector FullScale = FVector::OneVector;
        int32 InstanceIndex = INDEX_NONE;
    };

    struct FEruptSplinter
    {
        FVector Pos = FVector::ZeroVector;
        FVector Vel = FVector::ZeroVector;
        FRotator Rot = FRotator::ZeroRotator;
        FRotator AngVel = FRotator::ZeroRotator;
        float Scale = 1.f;
        float Age = 0.f;
        float Life = 0.85f;
        int32 InstanceIndex = INDEX_NONE;
        bool bActive = true;
    };

    TArray<FFangSpec> FangSpecs;
    TArray<FEruptSplinter> Splinters;
    FQuat HeroBaseRot = FQuat::Identity;
    FVector HeroBaseOffset = FVector::ZeroVector;
    FVector HeroFullScale = FVector::OneVector;

    TWeakObjectPtr<AController> DamageController;
    TWeakObjectPtr<AActor> DamageSource;
    float DamageAmount = 46.f;
    bool bWarningVisualsBuilt = false;
    bool bEruptionPresented = false;
    bool bClusterHoldSettled = false;
    bool bCollapseBurstPlayed = false;
    bool bSplintersDone = false;

    static constexpr float EruptRiseSeconds = 0.12f;
    static constexpr float HoldSeconds = 1.42f;
    static constexpr float ShatterCollapseSeconds = 0.16f;
    static constexpr float FrostLingerAfterShatter = 0.58f;

    double Clock() const;
    void ExecuteEruption();
    void BuildWindupVisuals();
    void ClearWindupVisuals();
    void BuildEruptionVisuals(bool bLateJoin);
    void Present(float DeltaSeconds);
};
