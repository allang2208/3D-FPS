#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "DemolisherBombProjectile.generated.h"

class AController;
class APawn;
class UAudioComponent;
class UDecalComponent;
class UDynamicMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraSystem;
class UPointLightComponent;
class USceneComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** Client-only lightweight ground scorch & rapid blast flash that cools and dissipates quickly via MID. */
UCLASS(Transient)
class FPSGAME_API ADemolisherScorchMark : public AActor
{
    GENERATED_BODY()
public:
    ADemolisherScorchMark();
    void InitScorch(const FVector& GroundPoint, const FVector& GroundNormal, float RadiusCM, bool bSelfDestructTier);
    virtual void Tick(float DeltaSeconds) override;

private:
    UPROPERTY() TObjectPtr<USceneComponent> RootScene;
    UPROPERTY() TObjectPtr<UDecalComponent> ScorchDecal;
    UPROPERTY() TObjectPtr<UPointLightComponent> BlastFlash;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ScorchMID;

    float Age = 0.f;
    float TotalLife = 3.2f;
    float HeatCoolDuration = 0.95f;
    float FadeStart = 1.15f;
    float InitialHeat = 0.85f;
    float PeakFlashLumens = 14000.f;
};

/**
 * Parabolic 3-stick bundled dynamite thrown by ADemolisherMinerZombie.
 * - Swept ballistic arc with slight ground settle; contact arms an independent 2.0s timed fuse.
 * - Survives stun/death of thrower once launched.
 * - Displays terrain-conforming red warning ring (reusing M_BellowRuptureRing) and registers with
 *   UExplosiveWarningSubsystem for HUD screen-edge explosive indicators.
 * - Reuses existing Fireball/Meteor/BellowSac explosion VFX, scorch decal, camera shake, and audio.
 */
UCLASS()
class FPSGAME_API ADemolisherBombProjectile : public AActor
{
    GENERATED_BODY()
public:
    ADemolisherBombProjectile();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void Launch(APawn* Source, const FVector& LaunchVelocity, float InBlastDamage, float InBlastRadius, float InFuseSeconds);

    bool IsSpent() const { return BurstAt >= 0.0; }
    bool IsArmed() const { return ContactAt >= 0.0; }
    float GetBlastRadius() const { return BlastRadius; }
    float FuseRemaining() const;
    float FuseProgress() const;
    bool ExposureTo(APawn* Player, float& OutDistance) const;

    static constexpr float CollisionRadius = 4.4f;

    /** Shared terrain-conforming multi-ring warning surface (UV.x=angle, UV.y=radius 0..1; never bridges ledges/stairs). */
    static bool BuildGroundWarningSurface(
        UWorld* World,
        const AActor* IgnoreActor,
        const FVector& Origin,
        const FVector& HintNormal,
        bool bUseHintNormal,
        float RadiusCM,
        UDynamicMeshComponent* TargetRing);

    /** Updates M_ExplosiveWarningZone CustomPrimitiveData (zero MID allocations). */
    static void UpdateGroundWarningMaterial(
        UDynamicMeshComponent* TargetRing,
        float FuseProgress,
        float UrgencyTier,
        float RadiusCM);

    /** Returns shared V2 translucent Cold Steel warning zone material (with fallback). */
    static UMaterialInterface* ResolveWarningZoneMaterial();

    /** Shared hostile-only AoE blast damage (ZERO friendly fire on other monsters; cover & IceWall occluded). */
    static void ApplyHostileBlastDamage(
        UWorld* World,
        const FVector& Origin,
        float RadiusCM,
        float CenterDamage,
        float EdgeDamageScale,
        float KnockbackSpeed,
        float KnockbackLift,
        AController* InstigatorCtrl,
        AActor* DamageCauser,
        const AActor* IgnoreActor);

    /** Shared client-side explosion presentation reusing Fireball / Meteor / BellowSac VFX, decals, camera shake & SFX. */
    static void SpawnExplosionPresentation(
        UWorld* World,
        const FVector& Origin,
        const FVector& SurfaceNormal,
        float RadiusCM,
        bool bSelfDestructTier,
        const AActor* IgnoreActor);

private:
    UPROPERTY(VisibleAnywhere, Category="DemolisherBomb") TObjectPtr<USceneComponent> RootScene;
    UPROPERTY(VisibleAnywhere, Category="DemolisherBomb") TObjectPtr<UStaticMeshComponent> BombMesh;
    UPROPERTY(VisibleAnywhere, Category="DemolisherBomb") TObjectPtr<UDynamicMeshComponent> WarningRing;
    UPROPERTY(VisibleAnywhere, Category="DemolisherBomb") TObjectPtr<UPointLightComponent> FuseLight;
    UPROPERTY(VisibleAnywhere, Category="DemolisherBomb") TObjectPtr<UAudioComponent> FuseAudio;

    UPROPERTY(EditDefaultsOnly, Category="DemolisherBomb") TObjectPtr<UStaticMesh> ProjectileMeshAsset;
    UPROPERTY(EditDefaultsOnly, Category="DemolisherBomb") TObjectPtr<UMaterialInterface> WarningRingMaterial;
    UPROPERTY(EditDefaultsOnly, Category="DemolisherBomb") TObjectPtr<USoundBase> ContactSound;
    UPROPERTY(EditDefaultsOnly, Category="DemolisherBomb") TObjectPtr<USoundBase> FuseSizzleSound;

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FuseEmberMID;

    UPROPERTY(Replicated) float BlastRadius = 300.f;
    UPROPERTY(Replicated) float FuseSeconds = 2.0f;
    UPROPERTY(Replicated) FVector SurfaceNormal = FVector::UpVector;
    UPROPERTY(Replicated) FVector ContactPoint = FVector::ZeroVector;
    UPROPERTY(Replicated) bool bSceneContact = false;
    UPROPERTY(Replicated) bool bSettledOnGround = false;
    UPROPERTY(Replicated) double BornAt = 0.0;
    UPROPERTY(Replicated) double ContactAt = -1.0;
    UPROPERTY(Replicated) double BurstAt = -1.0;

    FVector Velocity = FVector::ZeroVector;
    FRotator AngularVelocity = FRotator::ZeroRotator;
    int32 BounceCount = 0;
    TWeakObjectPtr<AController> DamageController;
    TWeakObjectPtr<AActor> DamageSource;
    float BlastDamage = 72.f;
    float SparkAccum = 0.f;
    bool bContactPresented = false;
    bool bBurstPresented = false;
    bool bWarningSurfaceBuilt = false;
    bool bWarningRefinedOnSettle = false;
    FVector WarningBuiltOrigin = FVector::ZeroVector;

    double Clock() const;
    static bool SweepFlight(UWorld* World, const AActor* Ignore, const AActor* Shooter, const FVector& Start, const FVector& End, FHitResult& OutHit);
    void Detonate();
    void Present(float DeltaSeconds);
};
