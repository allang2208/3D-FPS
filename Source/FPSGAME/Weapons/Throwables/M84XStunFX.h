#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraShakeBase.h"
#include "GameFramework/Actor.h"
#include "M84XStunFX.generated.h"

class UMaterialInstanceDynamic;
class UPointLightComponent;
class USceneComponent;
class UStaticMeshComponent;

/** Crisp 180 dB overpressure shock slap + disorienting concussion roll camera shake for M-84X 震撼弹. */
UCLASS()
class FPSGAME_API UM84XStunShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

	float Age = 0.f;
	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& Info) const override;
	virtual void StartShakePatternImpl(const FCameraShakePatternStartParams&) override { Age = 0.f; }
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& Result) override;
	virtual bool IsFinishedImpl() const override { return Age >= 0.62f; }
	virtual void StopShakePatternImpl(const FCameraShakePatternStopParams&) override { Age = 0.62f; }
};

UCLASS()
class FPSGAME_API UM84XStunCameraShake : public UCameraShakeBase
{
	GENERATED_BODY()
public:
	UM84XStunCameraShake(const FObjectInitializer& Initializer);
};

/**
 * Client-only AAA Flash-Bang / Concussion Stun VFX & Audio orchestrator for M-84X 震撼弹:
 *   1) 8,000,000 CD blinding white-cyan flash light (k=7.2 unshadowed, rapid 0.30s strobe decay)
 *   2) Tri-planar orthogonal 3D optical diffraction starburst (M_M84X_FlashStar) — visible from every angle
 *   3) Dual supersonic white-cyan overpressure domes + dual radial air-blast/dust rings + heat-refraction wave
 *   4) 8 pale silver-white magnesium-perchlorate concussion smoke puffs with smooth caustic Dissolve (0.06 -> 0.92)
 *   5) Niagara white-hot magnesium spark shower + grass blast impulse + 48kHz 180dB detonation audio
 *   6) Directional LOS-gated local player white flash camera fade + fading tinnitus ring + concussion camera shake
 * Zero Dedicated Server spawn/tick/render/audio cost.
 */
UCLASS(NotBlueprintable)
class FPSGAME_API AM84XStunFX : public AActor
{
	GENERATED_BODY()

public:
	AM84XStunFX();

	virtual void Tick(float DeltaSeconds) override;

	/** Spawn full AAA client-only concussion flash-bang burst (no-op on Dedicated Server). */
	static AM84XStunFX* SpawnStunBlastLocal(
		UWorld* World,
		const FVector& Origin,
		const FVector& SurfaceNormal,
		float BlastRadiusCM,
		const AActor* IgnoreActor = nullptr);

private:
	struct FSmokePuff
	{
		TObjectPtr<UStaticMeshComponent> Comp;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		FVector StartLocal = FVector::ZeroVector;
		FVector InitVelLocal = FVector::ZeroVector;
		FVector ScaleRatio = FVector::OneVector;
		float StartRadiusCm = 30.f;
		float EndRadiusCm = 140.f;
		float DragRate = 2.0f;
		float BuoyancyCmPerSec = 42.f;
		float Delay = 0.f;
		float Duration = 2.6f;
		float PeakOpacity = 0.62f;
		float InitYaw = 0.f;
		float YawRate = 0.f;
		float PitchRate = 0.f;
		float Seed = 0.f;
	};

	void InitStunBlast(const FVector& Origin, const FVector& SurfaceNormal, float BlastRadiusCM, const AActor* IgnoreActor);
	void EvaluateAtAge(float T);

	UPROPERTY()
	TObjectPtr<USceneComponent> Root;

	UPROPERTY()
	TObjectPtr<UPointLightComponent> FlashLight;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> FlashStarPlanes;

	UPROPERTY()
	TArray<TObjectPtr<UMaterialInstanceDynamic>> FlashStarMIDs;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> OuterShockDome;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> OuterShockDomeMID;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> InnerShockDome;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> InnerShockDomeMID;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> PrimaryDustRing;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> PrimaryDustRingMID;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> SecondaryDustRing;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SecondaryDustRingMID;

	UPROPERTY()
	TArray<TObjectPtr<UMaterialInstanceDynamic>> OwnedMIDs;

	TArray<FSmokePuff> SmokePuffs;

	float BlastRadius = 720.f;
	float PeakLightIntensity = 36.f;
	float Age = 0.f;
	float TotalLife = 3.6f;
	bool bInitialized = false;
};
