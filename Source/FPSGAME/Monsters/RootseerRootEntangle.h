#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RootseerRootEntangle.generated.h"

class ARootseerLordMonster;
class UAudioComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Replicated Skill 5 「根系缠绕 (Root Entangle)」 Ground Hazard & Purple Briar-Eye Magic Circle
 * (Phase 2 Rooted Tree Form Exclusive Ability for LORD Monster 「魔眼菌丝树精」).
 *
 * Modeled directly on `ASymbioticMeteorBarrage` (`SymbioticHeartCombatKit.{h,cpp}`):
 * - Phase 1 (0.00 .. LockTime = 1.05 s): Brand-new ArcaneCirclesV3 Royal Purple Briar-Eye Magic Circle
 *   (`M_RootseerLord_RootEntangleSigil`) actively tracks target's lead-predicted ground intercept via
 *   `MonsterSpellAim::PredictTargetPosition` + strictly horizontal `SnapToFloor` (+12 cm).
 * - Early Lock (t = 1.05 s): Locks permanently 0.45 s before eruption with a bright violet-lilac lock flash
 *   so attentive players have a fair reaction dodge window.
 * - Eruption (t = 1.50 s): 18 asymmetric sculpted dark-bark & mycelium root spires across 3 crooked variants
 *   (`SM_RootseerLord_EntangleRoot` Hooked Talon, `_B` Wide Arching Snare Claw, `_C` Twin-Twisted Helix Fangs)
 *   + a creeping radial ground-entangling briar web (`SM_RootseerLord_EntangleGroundWeb`, UV1 living growth!)
 *   + 56 swirling violet-ash eruption dust motes burst out inside `EntangleRadiusCm` (260 cm)!
 * - Immobilize & Physical DoT (3.00 s): Every struck opponent (respecting dodge i-frames & ally exemption) is:
 *     1) Bound/immobilized for 3.0 s via `UCombatStatusFormula::AddBind(3.0f)` (cannot move/dodge; replicated + HUD).
 *     2) Wrapped visually in a living upward-coiling crooked briar snare (`SM_RootseerLord_RootCage`) for 3.0 s.
 *     3) Dealt pure Physical Damage (`UEnemyMeleeDamage`) every 1.0 s for 3.0 s (3 pulses total).
 */
UCLASS(NotBlueprintable)
class FPSGAME_API ARootseerRootEntangleActor : public AActor
{
	GENERATED_BODY()

public:
	ARootseerRootEntangleActor();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Authority initialization invoked by ARootseerLordMonster on Skill 5 cast. */
	void ConfigureAndStartServer(
		ARootseerLordMonster* InOwnerBoss,
		APawn* InTarget,
		float InTelegraphDurationSeconds,
		float InLockBeforeEruptSeconds,
		float InRadiusCm,
		float InBindDurationSeconds,
		float InPhysicalDamagePerSec,
		float InLeadMaxDistanceCm = 340.f,
		float InLeadStrength = 0.82f);

	/** Cancels telegraph cleanly if Boss dies before the 1.5 s eruption triggers. */
	void CancelBeforeEruptionServer();

#if WITH_EDITOR
	/** Editor D3D12 visual QA helper: deterministically evaluates purple magic circle & erupting root thicket. */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	bool PreviewRootEntangleStage(float StageAgeSec, const FVector& GroundPos, float InRadiusCm = 260.f);
#endif

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UStaticMeshComponent> SigilMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UStaticMeshComponent> ShockRingMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UInstancedStaticMeshComponent> EruptingRootsISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UInstancedStaticMeshComponent> EruptingRootsISM_B;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UInstancedStaticMeshComponent> EruptingRootsISM_C;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UStaticMeshComponent> EntangleGroundWebMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UInstancedStaticMeshComponent> EruptionDustISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|RootEntangle")
	TObjectPtr<UPointLightComponent> SigilLight;

	UPROPERTY(ReplicatedUsing = OnRep_State) FVector_NetQuantize10 CurrentGroundPos = FVector::ZeroVector;
	UPROPERTY(Replicated) float EntangleRadiusCm = 260.f;
	UPROPERTY(Replicated) float TelegraphDurationSeconds = 1.50f;
	UPROPERTY(Replicated) float LockTimeSeconds = 1.05f;
	UPROPERTY(Replicated) float BindDurationSeconds = 3.00f;
	UPROPERTY(Replicated) double StartServerTime = 0.0;
	UPROPERTY(ReplicatedUsing = OnRep_State) bool bPositionLocked = false;
	UPROPERTY(ReplicatedUsing = OnRep_State) bool bErupted = false;
	UPROPERTY(ReplicatedUsing = OnRep_State) bool bFinished = false;
	UPROPERTY(ReplicatedUsing = OnRep_State) bool bCancelled = false;
	UPROPERTY(ReplicatedUsing = OnRep_State) uint8 PulseFlashSerial = 0;
	UPROPERTY(Replicated) TArray<TWeakObjectPtr<APawn>> TrappedVictims;

private:
	struct FRootSpireSeed
	{
		uint8 VariantIndex = 0; // 0=Hooked Talon (A), 1=Wide Arching Claw (B), 2=Twin Helix Fangs (C)
		float AngleRad = 0.f;
		float RadiusFrac = 0.5f;
		float PitchTiltDeg = 12.f;
		float RollTiltDeg = 0.f;
		float YawDeg = 0.f;
		float HeightScale = 1.0f;
		float WidthScale = 1.0f;
		float DelaySec = 0.f;
	};

	struct FDustMoteSeed
	{
		float AngleRad = 0.f;
		float RadiusFrac = 0.5f;
		float LaunchVelZ = 140.f;
		float RadialVel = 55.f;
		float SwirlRate = 1.8f;
		float BaseScale = 0.09f;
		float Phase = 0.f;
	};

	UFUNCTION() void OnRep_State();

	double GetServerClockSeconds() const;
	void SnapToFloor(const FVector& QueryXY, FVector& OutGroundPoint) const;
	void EruptAndBindTargetsServer();
	void ApplyEntanglePhysicalTickServer();
	void InitVisualsAndAudioLocal();
	void UpdateVisualsAtAgeLocal(float AgeSec, float DeltaSeconds);
	void UpdateTrappedVictimCagesLocal(float PostEruptAge, float RetractAlpha);
	void ClearVictimCagesLocal();

	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SigilMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShockRingMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> RootsWoodMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> GroundWebMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CageWoodMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> EruptionDustMID;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> VictimCageComps;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CachedRootCageMesh;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> CachedRootAttenuation;
	UPROPERTY(Transient) TObjectPtr<USoundBase> EruptWoodSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> CastWarnSound;

	TArray<FRootSpireSeed> SpireSeedsA;
	TArray<FRootSpireSeed> SpireSeedsB;
	TArray<FRootSpireSeed> SpireSeedsC;
	TArray<FTransform> SpirePosesA;
	TArray<FTransform> SpirePosesB;
	TArray<FTransform> SpirePosesC;
	TArray<FDustMoteSeed> DustSeeds;
	TArray<FTransform> DustPoses;

	TWeakObjectPtr<ARootseerLordMonster> OwnerBoss;
	TWeakObjectPtr<APawn> TargetPawn;
	FVector SmoothedVisualGroundPos = FVector::ZeroVector;
	float PhysicalDamagePerSec = 24.f;
	float LeadMaxDistanceCm = 340.f;
	float LeadStrength = 0.82f;
	float LocalFade = 0.f;
	float LocalPulseFlash = 0.f;
	int32 DamageTicksEmitted = 0;
	uint8 LastSeenPulseSerial = 0;
	bool bVisualsInit = false;
	bool bHasSmoothedVisualPos = false;
	bool bEruptAudioPlayedLocal = false;
};
