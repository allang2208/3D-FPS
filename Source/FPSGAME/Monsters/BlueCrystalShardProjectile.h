#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BlueCrystalShardProjectile.generated.h"

class AController;
class APawn;
class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class USceneComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Client-only sapphire crystal impact / shatter VFX (layered enhancement):
 * - Preserves original expanding jagged blue crystal shockwave ring (M_BlueCrystalSpider_Shockwave),
 *   14..28 tumbling 3D blue crystal debris chunks (SM_BlueCrystalSpider_Debris) with 1-bounce floor physics,
 *   soft camera-facing stone-dust puffs (M_SupportBeam_SlamDust), and UBellowSacCameraShake
 * - Adds BlueCrystalResearcher-style particle shatter bursts (EmitColdImpact + center/4-ring P_IceSpikeImpact +
 *   NS_IceWallLanding), 16..22 high-velocity outward flying sapphire splinters (SM_IceShard ISM), and brief shadow-free flash light
 * Zero cost on NM_DedicatedServer.
 */
UCLASS(Transient, NotBlueprintable)
class FPSGAME_API ABlueCrystalImpactVFX : public AActor
{
    GENERATED_BODY()
public:
    ABlueCrystalImpactVFX();
    void LaunchCrystalImpact(
        const FVector& Origin,
        const FVector& SurfaceNormal,
        float RadiusCM,
        int32 ShardCount = 18,
        bool bHeavySlam = false,
        float ShakeScale = 0.65f);
    virtual void Tick(float DeltaSeconds) override;

private:
    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> ShockwaveRing;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> CrystalShards;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> ShatterSplinters;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> DustPuffs;
    UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WaveMID;

    struct FShardState
    {
        FVector Pos = FVector::ZeroVector;
        FVector Vel = FVector::ZeroVector;
        FRotator Rot = FRotator::ZeroRotator;
        FRotator AngVel = FRotator::ZeroRotator;
        FVector Scale = FVector::OneVector;
        bool bBounced = false;
    };
    struct FFlyingSplinterState
    {
        FVector Pos = FVector::ZeroVector;
        FVector Vel = FVector::ZeroVector;
        FVector BaseScale = FVector::OneVector;
        float Age = 0.f;
        float Life = 0.58f;
        bool bActive = true;
    };
    struct FPuffState
    {
        FVector StartOffset = FVector::ZeroVector;
        FVector Dir = FVector::ForwardVector;
        float Speed = 130.f;
        float RiseSpeed = 65.f;
        float SizeStart = 32.f;
        float SizeEnd = 96.f;
        float Life = 0.65f;
        float Roll0 = 0.f;
        float RollVel = 28.f;
    };

    TArray<FShardState> Shards;
    TArray<FFlyingSplinterState> FlyingSplinters;
    TArray<FPuffState> Puffs;
    float FloorLocalZ = -2.f;
    float BlastRadiusCM = 220.f;
    float FlashPeakLumens = 15000.f;
    float Elapsed = 0.f;
    float Duration = 1.65f;
    float WaveDuration = 0.46f;
    bool bLaunched = false;
    bool bHasDustMaterial = false;
    bool bSplintersDone = false;
};

/**
 * Parabolic blue crystal shard hurled by ABlueCrystalOreSpider:
 * - Fixed ballistic arc (~0.85..1.15 s) that survives thrower stun or death once launched.
 * - Displays a terrain-conforming ground warning ring (R=220 cm) at predicted landing point on clients.
 * - Impact triggers hostile-only AoE damage (ZERO monster friendly fire, cover & IceWall occluded),
 *   sapphire shockwave + tumbling crystal shards + S_OreSpider_CrystalImpact audio.
 */
UCLASS()
class FPSGAME_API ABlueCrystalShardProjectile : public AActor
{
    GENERATED_BODY()
public:
    ABlueCrystalShardProjectile();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void Launch(
        APawn* Source,
        const FVector& LaunchVelocity,
        const FVector& InPredictedLanding,
        float InFlightDuration,
        float InImpactDamage,
        float InImpactRadius);

    static constexpr float CollisionRadius = 11.f;

private:
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalShard") TObjectPtr<USceneComponent> RootScene;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalShard") TObjectPtr<UStaticMeshComponent> ShardMesh;
    UPROPERTY(VisibleAnywhere, Category="BlueCrystalShard") TObjectPtr<UDynamicMeshComponent> WarningRing;

    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalShard") TObjectPtr<UStaticMesh> ShardMeshAsset;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalShard") TObjectPtr<UMaterialInterface> WarningRingMaterial;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalShard") TObjectPtr<USoundBase> ImpactSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalShard") TObjectPtr<USoundBase> HeavyImpactSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalShard") TObjectPtr<USoundBase> CrystalShatterSound;

    UPROPERTY(Replicated) float ImpactRadius = 220.f;
    UPROPERTY(Replicated) float FlightDuration = 1.0f;
    UPROPERTY(Replicated) FVector_NetQuantize PredictedLanding = FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantize ImpactPoint = FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal ImpactNormal = FVector::UpVector;
    UPROPERTY(Replicated) double BornAt = 0.0;
    UPROPERTY(Replicated) double ImpactAt = -1.0;
    UPROPERTY(Replicated) bool bImpacted = false;

    FVector Velocity = FVector::ZeroVector;
    FRotator AngularVelocity = FRotator(360.f, 220.f, 180.f);
    TWeakObjectPtr<AController> DamageController;
    TWeakObjectPtr<AActor> DamageSource;
    float ImpactDamage = 55.f;
    bool bWarningSurfaceBuilt = false;
    bool bImpactPresented = false;

    double Clock() const;
    static bool SweepFlight(
        UWorld* World,
        const AActor* Ignore,
        const AActor* Shooter,
        const FVector& Start,
        const FVector& End,
        FHitResult& OutHit);
    void ExecuteImpact(const FVector& HitLoc, const FVector& HitNormal);
    void Present(float DeltaSeconds);
};
