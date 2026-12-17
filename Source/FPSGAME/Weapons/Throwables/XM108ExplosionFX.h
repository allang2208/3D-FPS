#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraShakeBase.h"
#include "GameFramework/Actor.h"
#include "XM108ExplosionFX.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USoundAttenuation;
class UStaticMesh;
class UStaticMeshComponent;

namespace ThrowableAudio
{
	/** Cached GC-rooted 3D attenuation for grenade detonations (loud nearby, logarithmic fade to silence at ~54 m). */
	FPSGAME_API USoundAttenuation* GetBlastAttenuation();
	/** Cached GC-rooted 3D attenuation for grenade pin-pull / bounce / throw foley (~22 m max radius). */
	FPSGAME_API USoundAttenuation* GetFoleyAttenuation();
}

/** High-impact military frag grenade concussion camera shake pattern (sharp initial shock kick + damped pressure rumble). */
UCLASS()
class FPSGAME_API UXM108BlastShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

	float Age = 0.f;
	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& Info) const override;
	virtual void StartShakePatternImpl(const FCameraShakePatternStartParams&) override { Age = 0.f; }
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& Result) override;
	virtual bool IsFinishedImpl() const override { return Age >= 0.52f; }
	virtual void StopShakePatternImpl(const FCameraShakePatternStopParams&) override { Age = 0.52f; }
};

UCLASS()
class FPSGAME_API UXM108BlastCameraShake : public UCameraShakeBase
{
	GENERATED_BODY()
public:
	UXM108BlastCameraShake(const FObjectInitializer& Initializer);
};

/** Lightweight client-only physical tumbling actor for detached XM-108 Spoon or Hex Pull-Ring. */
UCLASS(NotBlueprintable)
class FPSGAME_API AXM108DetachedPart : public AActor
{
	GENERATED_BODY()

public:
	AXM108DetachedPart();

	static void SpawnLocal(
		UWorld* World,
		UStaticMesh* MeshAsset,
		const FTransform& WorldTransform,
		const FVector& LinearVel,
		const FVector& AngularVelDeg,
		float LifeSeconds = 4.0f);

private:
	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> PartMesh;
};

/**
 * Client-only AAA multi-layer military frag explosion orchestrator for GRENADE, FRAG, XM-108:
 *   1) Blinding white-amber flash light (k=7.2 unshadowed) + turbulent incandescent fireball cores + Niagara ExplosionRoil
 *   2) Dual supersonic Mach condensation shockwave domes + heat-refraction pulse
 *   3) Dual ground-hugging radial smoke/dust/mist blast skirts + 14 surging ground-rolling dust-mist billows
 *   4) 10 rising multi-lobe dark charcoal volumetric smoke plumes with warm bottom core bounce light
 *   5) Single-DrawCall ISM ballistic debris/shrapnel fountain + Niagara Dirt & Sparks + Grass blast impulse
 *   6) Ground scorch crater decal + distance-scaled UXM108BlastCameraShake + layered S_XM108_BlastCrack audio
 * Zero Dedicated Server spawn/tick/render cost.
 */
UCLASS(NotBlueprintable)
class FPSGAME_API AXM108ExplosionFX : public AActor
{
	GENERATED_BODY()

public:
	AXM108ExplosionFX();

	virtual void Tick(float DeltaSeconds) override;

	/** Spawn full AAA client-only blast presentation at Origin aligned to SurfaceNormal (no-op on Dedicated Server). */
	static AXM108ExplosionFX* SpawnBlastLocal(
		UWorld* World,
		const FVector& Origin,
		const FVector& SurfaceNormal,
		float BlastRadiusCM,
		const AActor* IgnoreActor = nullptr);

	/** Blueprint/Python QA entry point for deterministic D3D12 verification. */
	UFUNCTION(BlueprintCallable, Category = "Throwables|VFX")
	static AXM108ExplosionFX* SpawnBlastForQA(UObject* WorldContext, FVector Origin, FVector SurfaceNormal, float BlastRadiusCM);

	/** Deterministic simulation step helper used by offline D3D12 verification scripts as well as live Tick. */
	UFUNCTION(BlueprintCallable, Category = "Throwables|VFX")
	void AdvanceVisualTime(float NewAgeSeconds);

	/** Offline QA helper to evaluate a single-node AnimSequence at exact TimeSec cleanly in commandlet mode. */
	UFUNCTION(BlueprintCallable, Category = "Throwables|VFX")
	static void PoseSkeletalMeshForQA(class USkeletalMeshComponent* Comp, class UAnimSequence* Anim, float TimeSec);

private:
	struct FSmokeBillow
	{
		TObjectPtr<UStaticMeshComponent> Comp;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		FVector StartLocal = FVector::ZeroVector;
		FVector InitVelLocal = FVector::ZeroVector;
		FVector ScaleRatio = FVector::OneVector; // Allows ground-hugging oblate mist billows vs tall rising plumes
		float StartRadiusCm = 55.f;
		float EndRadiusCm = 190.f;
		float DragRate = 1.6f;
		float BuoyancyCmPerSec = 0.f;
		float Delay = 0.f;
		float Duration = 3.5f;
		float PeakOpacity = 0.85f;
		float YawRateDeg = 20.f;
		float PitchRateDeg = 12.f;
		float Seed = 0.f;
		bool bGroundMist = false;
	};

	struct FFireLobe
	{
		TObjectPtr<UStaticMeshComponent> Comp;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		FVector OffsetLocal = FVector::ZeroVector;
		float StartScale = 0.35f;
		float EndScale = 2.1f;
		float RiseCm = 75.f;
		float Delay = 0.f;
		float Duration = 0.42f;
		float Seed = 0.f;
	};

	struct FDebrisParticle
	{
		FVector PosLocal = FVector::ZeroVector;
		FVector VelLocal = FVector::ZeroVector;
		FRotator Rot = FRotator::ZeroRotator;
		FRotator AngVel = FRotator::ZeroRotator;
		FVector Scale = FVector::OneVector;
		float Life = 1.5f;
	};

	void InitBlast(const FVector& Origin, const FVector& SurfaceNormal, float BlastRadiusCM, const AActor* IgnoreActor);
	void EvaluateAtAge(float T);

	UPROPERTY()
	TObjectPtr<USceneComponent> Root;

	UPROPERTY()
	TObjectPtr<UPointLightComponent> BlastFlashLight;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> OuterShockDome;
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> OuterShockDomeMID;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> InnerShockDome;
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> InnerShockDomeMID;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> PrimaryMistRing;
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> PrimaryMistRingMID;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> SecondaryMistRing;
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SecondaryMistRingMID;

	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> DebrisISM;
	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> DebrisMID;

	UPROPERTY()
	TArray<TObjectPtr<UMaterialInstanceDynamic>> OwnedMIDs;

	TArray<FFireLobe> FireLobes;
	TArray<FSmokeBillow> Billows;
	TArray<FDebrisParticle> Debris;

	float Age = 0.f;
	float TotalLife = 5.6f;
	float BlastRadius = 680.f;
	float PeakLightIntensity = 18.f;
	bool bInitialized = false;
};
