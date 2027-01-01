#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RootseerLordDeathFX.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Client-only Chaos rigid-body fractured timber/bark/mycelium debris chunk for 「魔眼菌丝树精 (RootseerLord)」.
 *
 * Gravity, compound UCX, CCD and low-restitution wood. A rigid body can only
 * retire on a sustained, upward-facing world contact, never on an age limit.
 */
UCLASS(NotBlueprintable)
class FPSGAME_API ARootseerDeathDebrisChunk : public AActor
{
	GENERATED_BODY()

public:
	ARootseerDeathDebrisChunk();

	virtual void Tick(float DeltaSeconds) override;

	void LaunchWoodChunk(
		UStaticMesh* MeshAsset,
		UMaterialInterface* OverrideMat,
		const FVector& WorldPos,
		const FRotator& WorldRot,
		const FVector& Scale3D,
		const FVector& LinearVel,
		const FVector& AngularVelDeg,
		float MassKg,
		float LifeSeconds);

private:
	bool LaunchWhenReady();
	bool FindSupport(const FTransform& From, const FTransform& To, FHitResult& Contact, double& Gap) const;
	bool ReadSupportPose(FTransform& Out) const;
	void Settle(const FHitResult& Contact, double Gap);
	void BeginFreeFall();
	void StepFreeFall(float DeltaSeconds);

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> ChunkMesh;
	UPROPERTY()
	TObjectPtr<class UPhysicalMaterial> WoodSurface;

	FVector Velocity = FVector::ZeroVector;
	FVector Spin = FVector::ZeroVector;
	float Mass = 1.f;
	float StartupTime = 0.f;
	float ProbeTime = 0.f;
	float StillTime = 0.f;
	float UnsupportedTime = 0.f;
	bool bPendingLaunch = false;
	bool bFallback = false;
	bool bRestingOnMover = false;
	TWeakObjectPtr<UPrimitiveComponent> Support;
	int32 SupportItem = INDEX_NONE;
	FTransform SupportPose = FTransform::Identity;
};

/**
 * Client-only two-stage Death VFX & Fractured Debris orchestrator for 「魔眼菌丝树精 (RootseerLord)」:
 *   Stage 1 (Mid-Air Rupture, t=0.04s): Crimson-violet arcane eye rupture flash, expanding shockwave ring,
 *            early violet mycelium mist wisps, 2 splintered bark chips & soft shadow-free rupture light.
 *   Stage 2 (Ground Slam, t=1.22s):     5 snapped crown antler pieces launched from live branch_*_02 bones,
 *            3 torn bark/shelf-fungi slabs, 4 severed mycelium root clumps, 6 splinter twigs,
 *            expanding ground-dust impact ring, 6 billowing rising amethyst spore plumes & 18 single-draw
 *            instanced bioluminescent floating spore motes + proximity micro-shake.
 * Zero Dedicated Server spawn/tick/render cost.
 */
UCLASS(NotBlueprintable)
class FPSGAME_API ARootseerDeathBurstVFX : public AActor
{
	GENERATED_BODY()

public:
	ARootseerDeathBurstVFX();

	virtual void Tick(float DeltaSeconds) override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Stage 1: Mid-air arcane eye rupture flash, mist wisps & transient rupture light (Client-only). */
	static void SpawnMidAirRuptureLocal(
		UWorld* World,
		const USkeletalMeshComponent* MonsterMesh,
		const FVector& FallbackEyeWorld);

	/** Stage 2: Heavy ground slam fractured branch/bark/root Chaos scatter + spore plumes & motes (Client-only). */
	static void SpawnGroundSlamScatterLocal(
		UWorld* World,
		const USkeletalMeshComponent* MonsterMesh,
		const FVector& FloorOrigin);

private:
	enum class EBurstKind : uint8
	{
		MidAirRupture = 0,
		GroundSlam    = 1,
	};

	struct FPlumeAnim
	{
		TObjectPtr<UStaticMeshComponent> Comp;
		TObjectPtr<UMaterialInstanceDynamic> MID;
		FVector StartOffset = FVector::ZeroVector;
		FVector DriftVel = FVector::ZeroVector;
		float BaseScale = 1.f;
		float MaxScale = 2.f;
		float YawRate = 25.f;
		float Delay = 0.f;
		float Duration = 2.8f;
	};

	struct FSporeMote
	{
		FVector Offset = FVector::ZeroVector;
		FVector Vel = FVector::ZeroVector;
		float Phase = 0.f;
		float SwirlRadius = 18.f;
		float BaseScale = 0.06f;
		float Duration = 3.8f;
	};

	void InitMidAirRupture(const FVector& EyeWorld);
	void InitGroundSlam(const FVector& FloorOrigin, const FVector& ImpactCenter);

	UPROPERTY()
	TObjectPtr<USceneComponent> Root;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> ShockRingMesh;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> ShockRingMID;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> CoreFlashMesh;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> CoreFlashMID;

	UPROPERTY()
	TObjectPtr<UPointLightComponent> BurstLight;

	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> SporeMotesISM;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> SporeMotesMID;

	TArray<FPlumeAnim> Plumes;
	TArray<FSporeMote> Motes;

	EBurstKind Kind = EBurstKind::MidAirRupture;
	float Age = 0.f;
	float TotalLife = 4.4f;
	float InitialLightIntensity = 2.4f;
};
