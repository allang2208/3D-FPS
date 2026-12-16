#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RootseerSporeDomain.generated.h"

class UAudioComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USoundBase;
class UStaticMeshComponent;

/**
 * Persistent Replicated 30 m Radius × 10 s Purple Spore Dust Domain (「紫色孢子尘领域」)
 * released by LORD Monster 「魔眼菌丝树精 (ARootseerLordMonster)」 Skill 2.
 *
 * - Authoritative Server Behavior:
 *     - Persists independently for full `DomainDuration` (10.0 s) across `DomainRadius` (3000 cm / 30 m),
 *       even while Rootseer resumes drifting or chains into Skill 1 Void-Mycelium Purple Laser.
 *     - Pulses once per `TickInterval` (1.0 s, exact 10 authoritative pulses at t = 0.5, 1.5, ..., 9.5 s)
 *       on all living opposing pawns within the 30 m domain (respecting dodge i-frames & ally exemption):
 *         1) Deals pure unguardable Magic Damage (`UStatusMagicDamage`, mdef-mitigated).
 *         2) Drains `-2%` of max SAN (`UFPSSurvivalComponent::ApplySanityDamage`).
 *         3) Stacks `+1` layer of Drunk (`UFPSSurvivalComponent::AddIntoxication`, replicates HUD/camera sway).
 * - Client-Only Visuals & Spatial Audio (Zero Dedicated Server render/audio/MID overhead, 5 draw calls total):
 *     - Expanding initial spore burst shockwave ring (`SM_RootseerLord_ImpactRing` + `M_RootseerLord_RuptureFX`).
 *     - 30 m ground boundary ring + swirling floor haze (`M_RootseerLord_SporeDomainField`, 1.0 s tick ripples).
 *     - 30 m translucent perimeter spore-mist curtain (`M_RootseerLord_SporeDomainCurtain`, soft edges & camera fade).
 *     - 32 billowing violet spore plumes in 1 single ISM draw call (`SM_RootseerLord_SporePlume` + `M_RootseerLord_SporeDomainPlume`).
 *     - 180 floating bioluminescent purple spore dust motes in 1 single ISM draw call (`M_RootseerLord_SporeDustMote`).
 *     - Soft shadow-free purple center ambient glow (`k = 6.8`, `CastShadows = false`) & spatialized spore burst/drone audio.
 */
UCLASS(NotBlueprintable)
class FPSGAME_API ARootseerSporeDomainActor : public AActor
{
	GENERATED_BODY()

public:
	ARootseerSporeDomainActor();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Authoritative server initialization called by ARootseerLordMonster on Skill 2 release. */
	void InitializeDomainServer(
		AActor* InSourceMonster,
		AController* InSourceController,
		const FVector& InFloorOrigin,
		float InRadiusCm,
		float InDurationSec,
		float InTickIntervalSec,
		float InMagicDamagePerSec,
		float InSanLossPercentPerSec,
		float InDrunkStacksPerSec);

	bool IsDomainActive() const { return bDomainActive; }
	FVector GetDomainOrigin() const { return FVector(DomainOrigin); }
	float GetDomainRadius() const { return DomainRadius; }

#if WITH_EDITOR
	/** Editor D3D12 visual QA helper: deterministically evaluates all 30 m domain visuals at an exact age. */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	bool PreviewDomainAtAge(float AgeSec, float InRadiusCm = 3000.f, float InDurationSec = 10.f);
#endif

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain")
	TObjectPtr<UStaticMeshComponent> FieldDiscMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain")
	TObjectPtr<UStaticMeshComponent> PerimeterCurtainMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain")
	TObjectPtr<UStaticMeshComponent> BurstRingMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain")
	TObjectPtr<UInstancedStaticMeshComponent> DomainPlumesISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain")
	TObjectPtr<UInstancedStaticMeshComponent> DomainMotesISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain")
	TObjectPtr<UPointLightComponent> DomainGlowLight;

	UPROPERTY(ReplicatedUsing = OnRep_DomainConfig)
	FVector_NetQuantize10 DomainOrigin = FVector::ZeroVector;

	UPROPERTY(ReplicatedUsing = OnRep_DomainConfig)
	float DomainRadius = 3000.f;

	UPROPERTY(ReplicatedUsing = OnRep_DomainConfig)
	float DomainDuration = 10.f;

	UPROPERTY(ReplicatedUsing = OnRep_DomainConfig)
	float TickInterval = 1.f;

	UPROPERTY(ReplicatedUsing = OnRep_DomainConfig)
	double StartServerTime = 0.0;

	UPROPERTY(ReplicatedUsing = OnRep_DomainConfig)
	bool bDomainActive = false;

private:
	struct FDomainPlumeSeed
	{
		float AngleRad = 0.f;
		float RadiusFrac = 0.5f;
		float BaseZ = 35.f;
		float BaseScale = 2.5f;
		float YawRateDeg = 12.f;
		float BobPhase = 0.f;
		float BobAmp = 24.f;
		float OrbitSpeed = 0.04f;
	};

	struct FDomainMoteSeed
	{
		float AngleRad = 0.f;
		float RadiusFrac = 0.5f;
		float BaseZ = 90.f;
		float BaseScale = 0.16f;
		float OrbitSpeed = 0.12f;
		float RiseSpeed = 38.f;
		float Phase = 0.f;
		float SwirlAmp = 48.f;
	};

	UFUNCTION() void OnRep_DomainConfig();

	double GetServerClockSeconds() const;
	void ApplyDomainPulseServer();
	void InitVisualsAndAudioLocal();
	void UpdateVisualsAtAgeLocal(float AgeSec);
	void StopDomainAudioLocal(bool bPlayTail);

	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FieldDiscMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CurtainMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BurstRingMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PlumesMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MotesMID;

	UPROPERTY(Transient) TObjectPtr<UAudioComponent> DomainDroneAudio;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> DomainEdgeAudio;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SporeBurstSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SporeDroneSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SporeTailSound;

	TArray<FDomainPlumeSeed> PlumeSeeds;
	TArray<FDomainMoteSeed> MoteSeeds;
	TArray<FTransform> PlumePoses;
	TArray<FTransform> MotePoses;

	TWeakObjectPtr<AActor> SourceMonster;
	TWeakObjectPtr<AController> SourceController;
	float MagicDamagePerSec = 14.f;
	float SanityLossPercentPerSec = 2.f;
	float DrunkStacksPerSec = 1.f;
	int32 TicksEmitted = 0;
	bool bVisualsInitialized = false;
	bool bAudioStartedLocal = false;
	bool bAudioTailPlayedLocal = false;
};
