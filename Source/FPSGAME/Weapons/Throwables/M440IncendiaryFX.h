#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "M440IncendiaryFX.generated.h"

class UAudioComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
class UPointLightComponent;
class USceneComponent;
class UStaticMeshComponent;

/**
 * Client-only AAA Thermite / Incendiary Fire-Zone VFX & Audio orchestrator for M-440 INCENDIARY GRENADE:
 *   - Restored V1 Flame Stack (lush, unified, crisp):
 *     1) Blinding magnesium-white ignition flash -> flickering warm firelight (k=7.2 unshadowed, ue5-lighting-workflow compliant)
 *     2) V1 3 superheated white-gold thermite ignition fireball lobes at IgnitionOrigin + heat-refraction wave + NS_Spark_Burst
 *     3) V1 ground-hugging organic molten thermite slag & cracked ember pool (SM_M440_MoltenDisc + M_M440_MoltenPool) + scorch decal
 *     4) V1 single unified wind-reactive & perspective-aware roaring ground fire sea (NS_MeteorGroundFireR8 + UThermalTargetSubsystem)
 *     5) V1 single-DrawCall ISM 48-particle white-hot popping thermite spark fountain (SM_M440_SparkShard + M_M440_ThermiteSpark)
 *   - Preserved V2 Ground-Snap & Full XM-108-Caliber Smoke/Mist Suite:
 *     6) Decoupled IgnitionOrigin (hand/wall/impact) vs GroundOrigin (hard floor below) so hand-overcook never spawns mid-air fire
 *     7) Ground-hugging radial thermal soot/mist curtain (GroundMistRing) + 8 outward-rolling ImpactMistBillows (0.01 -> 3.6s)
 *     8) 10 continuous billowing charcoal smoke columns + 6 dedicated finale smoldering dissipation wisps (Dissolve 0.05 -> 0.92) + 48kHz audio
 * Zero Dedicated Server spawn/tick/render/audio cost.
 */
UCLASS(NotBlueprintable)
class FPSGAME_API AM440IncendiaryFX : public AActor
{
	GENERATED_BODY()

public:
	AM440IncendiaryFX();

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Spawn full AAA client-only thermite ignition + persistent fire zone (no-op on Dedicated Server). */
	static AM440IncendiaryFX* SpawnFireZoneLocal(
		UWorld* World,
		const FVector& GroundOrigin,
		const FVector& GroundNormal,
		const FVector& IgnitionOrigin,
		float RadiusCm,
		float BurnDurationSeconds,
		float InitialElapsedSeconds = 0.f,
		bool bHasGroundedFireZone = true);

	/**
	 * Spawn a trail-budgeted M-440 thermite ground fire patch (exact same approved MoltenPool + NS_MeteorGroundFireR8 +
	 * ISM ThermiteSparks + ScorchDecal + BillowSmoke ground treatment, with caller-controlled light/audio/shake flags
	 * so a multi-node Boss fire corridor stays strictly <= 2 firelights and 1 sliding audio loop!).
	 */
	static AM440IncendiaryFX* SpawnTrailPatchLocal(
		UWorld* World,
		const FVector& GroundOrigin,
		const FVector& GroundNormal,
		float RadiusCm,
		float BurnDurationSeconds,
		float InitialElapsedSeconds = 0.f,
		bool bAllowLight = false,
		bool bAllowIgniteAudio = false,
		bool bAllowLoopAudio = false,
		bool bAllowCameraShake = false);

	/** Deterministic simulation step helper (also callable from offline D3D12 verification if requested). */
	UFUNCTION(BlueprintCallable, Category = "Throwables|VFX")
	void AdvanceVisualTime(float NewAgeSeconds);

private:
	struct FThermiteFlashLobe
	{
		TObjectPtr<UStaticMeshComponent> Comp;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		FVector WorldBase = FVector::ZeroVector;
		float StartScale = 0.30f;
		float EndScale = 1.65f;
		float RiseCm = 75.f;
		float Delay = 0.f;
		float Duration = 0.55f;
		float Seed = 0.f;
	};

	struct FMistBillow
	{
		TObjectPtr<UStaticMeshComponent> Comp;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		FVector StartWorld = FVector::ZeroVector;
		FVector InitVelWorld = FVector::ZeroVector;
		FVector ScaleRatio = FVector::OneVector;
		float StartRadiusCm = 48.f;
		float EndRadiusCm = 195.f;
		float DragRate = 2.1f;
		float BuoyancyCmPerSec = 24.f;
		float Delay = 0.f;
		float Duration = 2.8f;
		float PeakOpacity = 0.72f;
		float YawRateDeg = 22.f;
		float PitchRateDeg = 26.f;
		float Seed = 0.f;
	};

	struct FRisingSmoke
	{
		TObjectPtr<UStaticMeshComponent> Comp;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		FVector BaseLocal = FVector::ZeroVector;
		FVector DriftVelLocal = FVector::ZeroVector;
		float CycleOffset = 0.f;
		float CycleDuration = 3.2f;
		float RiseVelCm = 145.f;
		float DragRate = 1.15f;
		float BuoyancyCm = 42.f;
		float StartRadiusCm = 48.f;
		float EndRadiusCm = 190.f;
		float PeakOpacity = 0.68f;
		float YawRateDeg = 22.f;
		float PitchRateDeg = 16.f;
		float Seed = 0.f;
		bool bFinaleDissipation = false;
		float FinaleStartAge = 0.f;
	};

	struct FSparkParticle
	{
		FVector SpawnLocal = FVector::ZeroVector;
		FVector VelocityLocal = FVector::ZeroVector;
		float CycleOffset = 0.f;
		float CycleLife = 0.95f;
		float Scale = 1.0f;
	};

	void InitFireZone(
		const FVector& GroundOrigin,
		const FVector& GroundNormal,
		const FVector& IgnitionOrigin,
		float RadiusCm,
		float BurnDurationSeconds,
		float InitialElapsedSeconds,
		bool bInHasGroundedFireZone,
		bool bInTrailPatchMode = false,
		bool bInAllowLight = true,
		bool bInAllowIgniteAudio = true,
		bool bInAllowLoopAudio = true,
		bool bInAllowCameraShake = true);

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<UPointLightComponent> FireLight;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> MoltenPoolMesh;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> MoltenPoolMID;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> GroundMistRing;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> GroundMistRingMID;
	UPROPERTY() TObjectPtr<UNiagaraComponent> GroundFireNiagara;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> SparkISM;
	UPROPERTY() TObjectPtr<UAudioComponent> FireLoopAudio;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> OwnedMIDs;

	TArray<FThermiteFlashLobe> FlashLobes;
	TArray<FMistBillow> ImpactMistBillows;
	TArray<FRisingSmoke> SmokeColumns;
	TArray<FSparkParticle> SparkParticles;

	FVector ZoneOrigin = FVector::ZeroVector;
	FVector ZoneNormal = FVector::UpVector;
	FVector IgnitionPoint = FVector::ZeroVector;
	float ZoneRadius = 460.f;
	float BurnDuration = 7.0f;
	float TotalLife = 11.0f;
	float Age = 0.f;
	float WindAccum = 0.f;
	float BaseFireLightIntensity = 9.5f;
	bool bGroundedZone = true;
	bool bTrailPatchMode = false;
	bool bAllowLightLocal = true;
	bool bInitialized = false;
	bool bLoopAudioFaded = false;
};
