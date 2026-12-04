#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/Actor.h"
#include "ForemanSkillVFX.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

/** Horizontal expanding semi-transparent red-and-white concentric shockwave ring emitted when Foreman casts Rally/Inspire. */
UCLASS()
class FPSGAME_API AForemanRallyWaveVFX : public AActor
{
    GENERATED_BODY()
public:
    AForemanRallyWaveVFX();
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|VFX")
    void InitializeWave(const FVector& GroundLocation, const FVector& GroundNormal, float MaxRadiusCM, float DurationSeconds = 1.15f);
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|VFX")
    void SetPreviewProgress(float Progress01, float MaxRadiusCM = 900.f);
    virtual void Tick(float DeltaSeconds) override;

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> WavePlane;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WaveMID;

    float Elapsed = 0.f;
    float Duration = 1.15f;
    float StartRadius = 70.f;
    float EndRadius = 1800.f;
    bool bPreviewLocked = false;
};

/** Continuously outward-expanding semi-transparent red-and-white foot ring aura on any monster buffed by Foreman's Inspire. */
UCLASS(ClassGroup=(Combat), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UForemanInspireAuraComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UForemanInspireAuraComponent();
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|VFX")
    void SetInspired(bool bInInspired);
    /** Headless verification helper: renders the continuously expanding foot ring at an explicit phase & alpha. */
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|VFX")
    void PreviewInspireAt(float InWaveTime, float InFade = 1.f);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    void EnsureVisualCreated();
    void UpdateGroundTransform(float DeltaTime, bool bForceTrace);

    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FootRingMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FootRingMID;

    bool bInspired = false;
    bool bPreviewMode = false;
    float FadeAlpha = 0.f;
    float WaveClock = 0.f;
    float TraceCooldown = 0.f;
    float CachedFootOffsetZ = -91.5f;
    FQuat CachedGroundQuat = FQuat::Identity;
    float RingRadiusCM = 108.f;
};

/** Underground emergence VFX: dark subterranean ground fissure + 52-billboard volumetric black coal-smoke plume. */
UCLASS()
class FPSGAME_API AForemanSummonSmokeVFX : public AActor
{
    GENERATED_BODY()
public:
    AForemanSummonSmokeVFX();
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|VFX")
    void InitializeEruption(const FVector& GroundLocation, const FVector& GroundNormal, float EmergeDurationSeconds = 2.38f, float PitRadiusCM = 92.f);
    /** Headless D3D12 verification helper: evaluates billowing black smoke & fissure at exact age & camera location. */
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|VFX")
    void SetPreviewAge(float InAgeSeconds, const FVector& CameraWorldLocation);
    virtual void Tick(float DeltaSeconds) override;

private:
    struct FSmokePuff
    {
        float Delay = 0.f;
        float Lifetime = 2.0f;
        float Angle = 0.f;
        float StartRadius = 24.f;
        float SpreadRadius = 64.f;
        float RiseHeight = 140.f;
        float SizeStart = 42.f;
        float SizeEnd = 132.f;
        float PeakAlpha = 0.72f;
        float SwirlRate = 0.7f;
        float Seed = 0.f;
        bool bGroundSkirt = false;
    };

    void BuildPuffSeeds(uint32 SeedVal);
    void EvaluateVisuals(float CurrentAge, const FVector& CameraWorldLocation);
    FVector ResolveActiveCameraLocation() const;

    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FissurePlane;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> SmokeClouds;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FissureMID;

    TArray<FSmokePuff> Puffs;
    TArray<FTransform> PuffTransforms;
    float Age = 0.f;
    float ActiveDuration = 2.38f;
    float TotalLifetime = 4.4f;
    float BasePitRadius = 92.f;
    bool bPreviewLocked = false;
};
