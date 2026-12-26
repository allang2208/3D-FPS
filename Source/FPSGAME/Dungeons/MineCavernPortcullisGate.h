#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MineCavernPortcullisGate.generated.h"

class UAudioComponent;
class UBoxComponent;
class UPointLightComponent;
class UPrimitiveComponent;
class USceneComponent;
class UStaticMeshComponent;

/** Functional role & visual lock semantics of a Quarry Cavern iron portcullis gate. */
UENUM(BlueprintType)
enum class EMineCavernGateMode : uint8
{
	CrimsonEventLock = 0, // Exit gate locked until the room's crimson high-risk event choice is resolved
	ThemeCombatEntry = 1, // Large theme room entrance: open initially, seals Entry-Only once player enters until room cleared
	ThemeCombatExit  = 2  // Large theme room exit: locked closed until all monsters/boss in the room are cleared
};

/**
 * Replicated 3-Tier Telescoping Forged-Iron Mine Portcullis Gate.
 *
 * Geometry contract (matched 1:1 to SM_CAV_M_PortalSocketCollar V2 & standardized OpenVDB tunnel throat):
 *  - Origin (0,0,0) = exact doorway seam floor center; local +X = doorway forward axis (YawDeg).
 *  - SM_CAV_MineGate_Frame: static recessed iron C-channel tracks (Y=+/-184..229, Z=-44..376) + winch hood (Z=354..416).
 *  - 3 telescoping iron leaves cropped from SM_CAV_R12_RewardPortcullisLeaf:
 *      LeafLower (Z=-4..134, lift +338 -> rests at Z=334..472)
 *      LeafMid   (Z=120..252, lift +214 -> rests at Z=334..466)
 *      LeafUpper (Z=240..372, lift +100 -> rests at Z=340..472)
 *  - Closed (OpenAlpha=0): 100% solid 392x372 cm barricade + BlockAll GateBarrier (0 capsule bypass holes!).
 *  - Open   (OpenAlpha=1): >= 332 cm clear headroom, max leaf Z=472 cm (< 482 cm VDB roof crust -> zero roof poke-through!).
 *  - Supports Abandoned-Facility-style Entry-Only teammate admission (late outside teammates walk in freely).
 */
UCLASS()
class FPSGAME_API AMineCavernPortcullisGate : public AActor
{
	GENERATED_BODY()

public:
	AMineCavernPortcullisGate();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Selects ground-rising Gothic iron portcullis (fused inside Vine Arch with flush ground slot) instead of mine frame.
	 *  Call on authority before ConfigureGate; Quarry Cavern & Hidden Passage keep default false (3-tier telescoping mine frame). */
	void SetGroundRisingStyle(bool bEnable);

	/** Initializes room ownership, mode, initial lock/open state, and loads gate kit meshes. */
	void ConfigureGate(
		FName InRoomCode,
		EMineCavernGateMode InMode,
		bool bInitiallyLocked,
		bool bInitiallyOpen,
		bool bInEntryOnly);

	/** Locks or unlocks the gate authoritatively; triggers smooth 0.95s telescoping lift/drop + 3D iron SFX. */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Gate")
	void SetGateLocked(bool bLocked, bool bInstant = false);

	/** Directly snaps or animates open fraction [0=Closed, 1=Open] (useful for Editor QA & scripted cues). */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Gate")
	void SetGateOpenState(bool bOpen, bool bInstant = false);

	UFUNCTION(BlueprintPure, Category = "MineCavern|Gate")
	bool IsGateLocked() const { return bNetLocked; }

	UFUNCTION(BlueprintPure, Category = "MineCavern|Gate")
	bool IsGateOpen() const { return CurrentOpenAlpha >= 0.95f; }

	UFUNCTION(BlueprintPure, Category = "MineCavern|Gate")
	FName GetRoomCode() const { return NetRoomCode; }

	UFUNCTION(BlueprintPure, Category = "MineCavern|Gate")
	EMineCavernGateMode GetGateMode() const { return NetGateMode; }

	UFUNCTION(BlueprintPure, Category = "MineCavern|Gate")
	bool IsEntryOnlyGate() const { return bNetEntryOnly; }

	/** True when Pawn's collision capsule currently overlaps the gate drop zone (avoids slamming onto a player). */
	bool IsSweepOccupied(const APawn* Pawn) const;

	/** True when an Entry-Only locked gate currently has an outside teammate walking in. */
	bool WantsInboundOpening() const { return bNetEntryOnly && bNetLocked && !InboundCapsules.IsEmpty(); }

	static constexpr float TravelSeconds       = 0.95f;
	static constexpr float LowerLiftCm         = 338.0f;
	static constexpr float MidLiftCm           = 214.0f;
	static constexpr float UpperLiftCm         = 100.0f;
	static constexpr float GroundRisingSinkCm  = 475.0f;

private:
	UFUNCTION()
	void OnRep_GateState();

	void EnsureMeshesLoaded();
	void ApplyLeafTransforms(float Alpha);
	void RefreshBarrierAndIndicator();
	void UpdateInboundAccess(bool bStartingLock = false);
	void ClearInboundAccess();
	void SetInboundAccess(UPrimitiveComponent* Capsule, bool bAllowed);
	void PlayGateAudio(bool bOpening);

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USceneComponent> GateRoot;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> FrameMesh;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> LeafLowerMesh;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> LeafMidMesh;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> LeafUpperMesh;

	/** Full-aperture BlockAll collision seal active whenever the gate is locked or leaves have not cleared headroom. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UBoxComponent> GateBarrier;

	/** Subtle seal indicator light under winch hood (Crimson for high-risk events, Forge-Amber for theme rooms; skipped on DS). */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UPointLightComponent> SealIndicatorLight;

	/** Forged-iron portcullis open/close audio (matches Town AHighVillageGate S_VillageIronGate). */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UAudioComponent> GateMotionAudio;

	UPROPERTY(ReplicatedUsing = OnRep_GateState)
	FName NetRoomCode = NAME_None;

	UPROPERTY(ReplicatedUsing = OnRep_GateState)
	EMineCavernGateMode NetGateMode = EMineCavernGateMode::CrimsonEventLock;

	UPROPERTY(ReplicatedUsing = OnRep_GateState)
	bool bNetLocked = true;

	UPROPERTY(ReplicatedUsing = OnRep_GateState)
	bool bNetEntryOnly = false;

	UPROPERTY(ReplicatedUsing = OnRep_GateState)
	float NetTargetOpen = 0.0f;

	/** When true, uses flush ground slot + single Gothic wrought-iron portcullis rising out of the ground (Z=-475 -> 0). */
	UPROPERTY(ReplicatedUsing = OnRep_GateState)
	bool bNetGroundRisingStyle = false;

	float CurrentOpenAlpha = 0.0f;
	float LastAppliedAlpha = -1.0f;
	bool bVisualsInitialized = false;
	bool bAppliedGroundRisingVisuals = false;
	bool bHadPriorRepState = false;
	float LastRepTargetOpen = 0.0f;
	bool bLastInboundOpening = false;

	TSet<TWeakObjectPtr<UPrimitiveComponent>> InboundCapsules;
};
