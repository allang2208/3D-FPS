#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "PavelCrystalNovaFX.generated.h"

class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class UStaticMeshComponent;

/** Local-only presentation sampled by Pavel's existing tick from the replicated server clock. */
UCLASS(Transient)
class UPavelCrystalNovaFX : public USceneComponent
{
	GENERATED_BODY()

public:
	static constexpr float WaveSeconds = 1.16f;
	static constexpr float OriginHeightCM = 103.f;
	static float WaveRadiusAt(float Age, float OuterRadius)
	{
		const float T = FMath::Clamp(Age / WaveSeconds, 0.f, 1.f);
		return FMath::Lerp(28.f, OuterRadius, T*(.68f+.32f*T));
	}
	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out);
	void Build(bool bUseStaffTip = true);
	void HideEffect();

	// Return true only on the first sample of each cue, for local audio.
	bool ShowGather(const FVector& Center, float Started, float Progress);
	bool ShowBurst(const FVector& Center, float Released, float Age, float RadiusCM);

private:
	void SetUpSeal(const FVector& Center);
	void PlaceImpact(const FVector& Center);
	void SetMaterials(float Charge, float Burst);
	void AnimateParticles(float Charge, float Burst, float Radius);
	void Illuminate(float Power, const FVector& Offset);

	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Tiles;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Sparks;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Dome;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Wave;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Echo;
	UPROPERTY() TObjectPtr<UDynamicMeshComponent> Seal;
	UPROPERTY() TObjectPtr<UDynamicMeshComponent> Impact;
	UPROPERTY() TObjectPtr<UPointLightComponent> Radiance;
	UPROPERTY() TObjectPtr<UMaterialInterface> SealBase;
	UPROPERTY() TObjectPtr<UMaterialInterface> ImpactBase;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> TileMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SparkMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> VeilMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SealMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> WaveMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> EchoMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> ImpactMaterial;

	FVector ImpactOffset = FVector::ZeroVector;
	TArray<FTransform> TileTransforms;
	TArray<FTransform> SparkTransforms;
	float LastGather = -1.f;
	float LastBurst = -1.f;
	bool bStaffTip = true;
	bool bActive = false;
};
