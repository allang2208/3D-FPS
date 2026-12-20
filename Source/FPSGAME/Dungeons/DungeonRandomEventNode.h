#pragma once

#include "CoreMinimal.h"
#include "DungeonAttributeCheck.h"
#include "GameFramework/Actor.h"
#include "../UI/ColdSteelNpcDialogueSpeech.h"
#include "DungeonRandomEventNode.generated.h"

class APlayerController;
class APawn;
class AChainWatcherMonster;
class AEyelessWatcherMonster;
class AMirrorPhantomBoss;
class UEerieMirrorReflectionComponent;
class UAudioComponent;
class UCapsuleComponent;
class UNiagaraComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class ADungeonRandomEventNode;

DECLARE_MULTICAST_DELEGATE_OneParam(FOnDungeonEventNodeResolved, ADungeonRandomEventNode*);

/** Authoritative outcome type for universal dungeon random events. */
UENUM(BlueprintType)
enum class EDungeonEventOutcomeType : uint8
{
	None = 0,
	RewardPotion = 1,
	RewardEnhancementStone = 2,
	TrapTrueDamage = 3,
	RewardSouls = 4,
	TrapAmbush = 5,
	RewardBlessing = 6,
	RewardDemonPact = 7,
	TrapDebuff = 8
};

/** Single selectable option rendered inside the full-width RPG Cold Steel dialogue card. */
struct FDungeonEventChoiceSpec
{
	FString Label;
	FString CheckBadge;
	FString DetailHint;
	FString TrailingTag;
	EDungeonCheckAttribute CheckAttribute = EDungeonCheckAttribute::None;
	float SuccessRatePct = -1.f;
	float CheckBonusPct = 0.f;
	bool bHighlightGold = false;
	bool bHighRisk = false;
	bool bIsLeave = false;
	bool bEnabled = true;
};

/** Server-authoritative resolution payload returned to the initiating player's dialogue UI. */
struct FDungeonEventResolution
{
	EDungeonEventOutcomeType OutcomeType = EDungeonEventOutcomeType::None;
	FString ResultNarrative;
	FString SummaryBadge;
	float TrueDamageDealt = 0.f;
	int32 RevealedMapDepth = 0;
	bool bConsumed = false;
};

/**
 * Reusable Universal Dungeon Random Event interactable actor.
 *
 * Supported EventId templates:
 *  - "supplyPile"      : Adventurer's Relic Pile (SM_DungeonEvent_SupplyPile)
 *                        -> Agility / Strength / Leave; failure costs 10% maximum health.
 *  - "mysteriousChest" : Articulated Mystery Chest (SM_DungeonEvent_MysteryChest_Base + hinged Lid)
 *                        -> 2 choices (open / leave -> souls / enhancement stone / 2 Miner + 1 LanternMiner ambush)
 *                        -> Plays weighted 4-phase 0.95s lid open animation + Foley SFX, then rests permanently at -106 deg open!
 *  - "goddessStatue"   : Ancient Goddess Statue (SM_GoddessStatue_Diana)
 *                        -> 4 choices (3 distinct 10-minute timed combat buffs + leave, zero gift items)
 *                        -> Applies live 600s timed buffs to UColdSteelStatusModel + M:SS HUD status tile + holy chime SFX!
 *  - "demonStatue"     : Ancient Succubus Demon Statue (SM_DungeonEvent_DemonStatue)
 *                        -> Sacrifice 30% current HP/MP (non-lethal) for +20% ATK/MATK or 4 stones; refusal starts combat.
 *
 * Visual & Interaction Contract:
 *  - PropMesh (+ PropLidMesh on chests): solid complex collision + NPC-identical green focus outline (M_ResidentFocusOutline).
 *  - BeaconPillarMesh (SM_DungeonEvent_GoldPillar) + BeaconGlowLight: additive golden beacon pillar
 *    tagged "Warehouse.SkipOutline" so only prop meshes receive the green outline; skipped on
 *    NM_DedicatedServer; COMPLETELY hidden/cleared (including chest inner gold seam) after interaction.
 */
UCLASS()
class FPSGAME_API ADungeonRandomEventNode : public AActor
{
	GENERATED_BODY()

public:
	ADungeonRandomEventNode();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Tick(float DeltaSeconds) override;

	/** Event template identifier ("supplyPile" | "mysteriousChest" | "goddessStatue" | "demonStatue"). Replicated to clients. */
	UPROPERTY(ReplicatedUsing = OnRep_EventConfig, EditAnywhere, BlueprintReadWrite, Category = "Dungeon Event")
	FName EventId = TEXT("supplyPile");

	/** Transition room code where this node spawned (e.g. "M6"). */
	UPROPERTY(ReplicatedUsing = OnRep_EventConfig, EditAnywhere, BlueprintReadWrite, Category = "Dungeon Event")
	FString RoomCode;

	/** Deterministic seed combining dungeon run seed & room index. */
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "Dungeon Event")
	int32 EventSeed = 0;

	/** Dungeon tier/grade ("F".."A"), defaults to "D" for White Cliffs Cavern. */
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "Dungeon Event")
	FString EventGrade = TEXT("D");

	/** Authoritative flag mirrored to clients so golden beacon VFX hides and chest opens consistently across network. */
	UPROPERTY(ReplicatedUsing = OnRep_ConsumedState, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bConsumedOnServer = false;

	/** True once a dynamiteMagazine check fails and triggers the meteor-style ground blast; hides & clears PropMesh permanently. */
	UPROPERTY(ReplicatedUsing = OnRep_DynamiteDetonated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bDynamiteDetonated = false;

	/** True once a toxicGasVent check fails and releases persistent room-wide green toxic gas (+1 poison stack / 0.5s). */
	UPROPERTY(ReplicatedUsing = OnRep_ToxicGasReleased, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bToxicGasReleased = false;

	/** True once a player succeeds stoking the minersRationCache campfire (boosts live flame & warm hearth glow). */
	UPROPERTY(ReplicatedUsing = OnRep_CampfireStoked, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bCampfireStoked = false;

	/** True once a player offers a carried wooden torch at mineSpiritShrine, igniting live 3D fire in its right iron brazier. */
	UPROPERTY(ReplicatedUsing = OnRep_ShrineBrazierLit, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bShrineBrazierLit = false;

	/** True when this crimson high-risk event seals the room's exit iron portcullis until a choice is committed. */
	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bLocksExitGate = false;

	/** True once a player chooses Option 2 ("砸碎镜子") on eerieMirror; swaps planar mirror glass to shattered shards & stops live silhouette capture. */
	UPROPERTY(ReplicatedUsing = OnRep_MirrorShattered, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bMirrorShattered = false;

	/** Authoritative stage of HedgeMaze Crimson Event 「游荡的观者 (wanderingWatcher)」: 0=Wandering, 1=TransformedIntoCombat. */
	UPROPERTY(ReplicatedUsing = OnRep_WanderingWatcherState, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	uint8 WanderingWatcherStage = 0;

	/** Replicated live wander offset (cm, local to SceneRoot) of the wandering eyeless watcher. */
	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	FVector_NetQuantize WanderingWatcherLocalOffset = FVector::ZeroVector;

	/** Replicated facing yaw (deg, world space) of the wandering eyeless watcher. */
	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	float WanderingWatcherWorldYaw = 0.f;

	/** Replicated gait flag: true while pacing to the next room waypoint (plays A_ChainWatcher_Walk), false while paused (Idle). */
	UPROPERTY(ReplicatedUsing = OnRep_WanderingWatcherState, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bWanderingWatcherWalking = false;

	/** Server-side multicast delegate broadcast the instant a player commits a choice (used by MineCavernProgressionSubsystem). */
	FOnDungeonEventNodeResolved OnEventResolved;

	void SetLocksExitGate(bool bLocks) { bLocksExitGate = bLocks; }
	bool LocksExitGate() const { return bLocksExitGate; }

	/** Initializes identity & visual components right after spawn (safe on server, client, and editor preview). */
	void ConfigureEvent(FName InEventId, const FString& InRoomCode, int32 InEventSeed, const FString& InGrade = TEXT("D"));

	/** Supplies world-space room anchors (E_SpawnA/B/C, E_FlankA/B) for strict safe ambush spawns. */
	void SetAmbushSpawnAnchors(const TArray<FVector>& InWorldAnchors);

	/** Headless QA helper: audits every authored ambush anchor & simulated normal/elite squad placement against live NavMesh & collision. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	FString AuditAmbushSpawnsJson() const;

	/** Headless QA helper (Editor-only): unlocks ENavigationBuildLock and synchronously builds Recast/APS NavMesh around Center±Extent. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event", meta = (WorldContext = "WorldContext"))
	static bool ForceBuildNavMeshForQA(UObject* WorldContext, FVector Center, FVector Extent);

	/** Headless QA helper: tests whether an arbitrary world-space probe point passes FindClearAmbushSpot (for negative culvert/chasm tests). */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	bool TestProbeAmbushSpotForQA(FVector WorldProbe, bool bAsForeman = false) const;

	/** Supplies the enclosing room's exact interior oriented bounding box & walkable floor anchors for room-wide hazards. */
	void SetRoomHazardVolume(
		const FVector& InWorldCenter,
		const FRotator& InWorldRotation,
		const FVector& InHalfExtent,
		const TArray<FVector>& InInteriorAnchors);

	bool IsMysteryChest() const { return EventId == FName(TEXT("mysteriousChest")); }
	bool IsSupplyPile() const { return EventId == FName(TEXT("supplyPile")); }
	bool IsGoddessStatue() const { return EventId == FName(TEXT("goddessStatue")); }
	bool IsDemonStatue() const { return EventId == FName(TEXT("demonStatue")); }
	bool IsAbandonedOreCart() const { return EventId == FName(TEXT("abandonedOreCart")); }
	bool IsForemanLedger() const { return EventId == FName(TEXT("foremanLedger")); }
	bool IsExposedCrystalVein() const { return EventId == FName(TEXT("exposedCrystalVein")); }
	bool IsDynamiteMagazine() const { return EventId == FName(TEXT("dynamiteMagazine")); }
	bool IsToxicGasVent() const { return EventId == FName(TEXT("toxicGasVent")); }
	bool IsMinersRationCache() const { return EventId == FName(TEXT("minersRationCache")); }
	bool IsCanaryCage() const { return EventId == FName(TEXT("canaryCage")); }
	bool IsMineSpiritShrine() const { return EventId == FName(TEXT("mineSpiritShrine")); }
	bool IsKarstMineralSpring() const { return EventId == FName(TEXT("karstMineralSpring")); }
	bool IsLanternCode() const { return EventId == FName(TEXT("lanternCode")); }
	bool IsCursedBrokenBridge() const { return EventId == FName(TEXT("cursedBrokenBridge")); }
	bool IsEerieMirror() const { return EventId == FName(TEXT("eerieMirror")); }
	/** HedgeMaze Crimson Event 「游荡的观者」: blind eyeless watcher pacing the courtyard (Offer Horrific Eyeball -> Frenzied Lantern Watcher + Mod Blueprint / Offer Forget-Me-Not [WIP] / T4 Agility Ambush -> Eyeless Watcher). */
	bool IsWanderingWatcher() const { return EventId == FName(TEXT("wanderingWatcher")); }
	/** HedgeMaze Gold Event #7 「诡异的幽光枯树」: Bell-hung hollow dead tree with a breathing cyan ghost-light inside the trunk cavity & drifting wisp motes (options & checks deferred for future design). */
	bool IsEerieGlowDeadTree() const { return EventId == FName(TEXT("eerieGlowDeadTree")); }
	/** HedgeMaze Gold Event #8 「幽灵蔷薇」: Pale thorn rose tree whose six blooms & two buds breathe a cold cyan ghost-light with hovering petal motes (options & checks deferred for future design). */
	bool IsGhostRose() const { return EventId == FName(TEXT("ghostRose")); }
	bool IsBridgeAmbushActive() const;
	/** Unified 2-color beacon rule: High-Risk / Special / Cursed events glow Crimson; standard events glow Gold. */
	bool IsHighRiskCrimsonEvent() const;

	/** Stable idempotent claim key persisted into FColdSteelProfile::DungeonRun::Claimed when a run is active. */
	FName GetClaimKey() const;

	/** True once this player has resolved (rewarded or trapped) this node in the current session/run. */
	bool IsCompletedFor(const APlayerController* PC) const;

	/** True when this player can highlight & press E to open the event dialogue. */
	bool CanInteract(const APlayerController* PC) const;

	/** True when Pawn is within valid interaction distance (cm). */
	bool IsWithinInteractRange(const APawn* Pawn) const;

	/** Marks node completed on the local client, extinguishes ALL golden glow VFX, and plays chest lid open animation. */
	void MarkCompletedLocally(const APlayerController* PC);

	/** Toggles BeaconPillarMesh + BeaconGlowLight + chest emissive seam visibility cleanly. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	void SetBeaconActive(bool bActive);

	/** Starts the weighted 0.95s lid-opening animation (or snaps immediately to final open state when bInstant=true). */
	void StartChestOpenAnimation(bool bInstant = false);

	/** Immediately sets Mystery Chest to either final open state (-106 deg, gold hidden) or closed (0 deg), zero Tick. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	void SetChestOpenPoseInstant(bool bOpen);

	/**
	 * Detonates a failed Dynamite Magazine: plays the Meteor ground-impact explosion VFX/shockwave/audio/shake
	 * and permanently vanishes PropMesh + beacon while keeping the Actor alive for any active result dialogue.
	 */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	void TriggerDynamiteDetonation();

	/** Transient multicast triggering Meteor ground-impact blast visuals/audio/shake on all clients (skipped on Dedicated Server). */
	UFUNCTION(NetMulticast, Unreliable)
	void MulticastPlayDynamiteExplosion(FVector_NetQuantize BlastOrigin);

	/** True once a failed toxicGasVent check has flooded the enclosing room with green poison fog. */
	UFUNCTION(BlueprintPure, Category = "Dungeon Event")
	bool IsToxicGasReleased() const { return bToxicGasReleased; }

	/** Releases room-wide green toxic fog matched to this room's exact geometry & starts 0.5s/stack poison ticks. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	void TriggerToxicGasRelease();

	/** Returns true iff WorldPoint lies inside this room's toxic gas OBB & unobstructed walkable cavity (no wall bleed). */
	UFUNCTION(BlueprintPure, Category = "Dungeon Event")
	bool IsPointInsideToxicGasRoom(const FVector& WorldPoint, const AActor* IgnoreActor = nullptr) const;

	/** Advances room toxic gas Niagara simulation offline for deterministic headless D3D12 visual QA captures. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	void PrewarmToxicGasVisualsForQA(float SimSeconds = 4.5f);

	/** Advances minersRationCache campfire Niagara simulation offline for deterministic headless D3D12 visual QA captures. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	void PrewarmCampfireVisualsForQA(float SimSeconds = 1.6f, bool bStoked = false);

	/** Lights or extinguishes mineSpiritShrine iron brazier live 3D fire offline for deterministic headless D3D12 visual QA captures. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event")
	void PrewarmShrineBrazierForQA(float SimSeconds = 1.6f, bool bLit = true);

	/** Localized display title shown on crosshair card & NPC dialogue header. */
	FString GetDisplayName() const;

	/** Secondary role tag shown beside display name in the dialogue header. */
	FString GetRoleTag() const;

	/** Crosshair action verb when ready vs completed. */
	FString GetInteractVerb(bool bCanAct) const;

	/** Atmospheric narrative passages displayed in SColdSteelNpcSpeech before player chooses. */
	TArray<FColdSteelSpokenPassage> BuildIntroPassages() const;

	/** Ordered choice cards shown at the bottom of the dialogue box (keys 1..N); computes live attribute check % for PC. */
	TArray<FDungeonEventChoiceSpec> BuildChoices(const APlayerController* PC = nullptr) const;

	/**
	 * Executes the player's chosen option authoritatively on the server (or standalone).
	 * Grants rewards (potions / souls / enhancement stones), deals 20% MaxHP true damage,
	 * or triggers an ambush spawning 2 MinerZombies + 1 LanternMinerZombie around the chest.
	 */
	FDungeonEventResolution ResolveChoiceOnAuthority(APlayerController* PC, int32 ChoiceIndex);

	/** Plays the distinct 2D outcome cue (S_DungeonEvent_Reward vs S_DungeonEvent_Trap) on the local player. */
	static void PlayOutcomeCue(const UObject* WorldContext, EDungeonEventOutcomeType OutcomeType);

	/** Maximum interaction reach for low-profile floor event props (cm). */
	static constexpr float EventInteractReachCm = 340.f;

	/** Server-side tolerance for interaction distance check (cm). */
	static constexpr float EventServerMaxRangeCm = 460.f;

	UStaticMeshComponent* GetPropMesh() const { return PropMesh; }
	UStaticMeshComponent* GetPropLidMesh() const { return PropLidMesh; }
	UStaticMeshComponent* GetBeaconPillarMesh() const { return BeaconPillarMesh; }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	UFUNCTION()
	void OnRep_MirrorShattered();

	UFUNCTION()
	void OnRep_WanderingWatcherState();

	UFUNCTION()
	void OnRep_EventConfig();

	UFUNCTION()
	void OnRep_ConsumedState();

	UFUNCTION()
	void OnRep_DynamiteDetonated();

	UFUNCTION()
	void OnRep_ToxicGasReleased();

	UFUNCTION()
	void OnRep_CampfireStoked();

	UFUNCTION()
	void OnRep_ShrineBrazierLit();

	void RefreshCampfireVisuals();
	void ClearCampfireVisuals();
	void RefreshSpringVisualsAndAudio();
	void ClearSpringAudio();

	void ApplyDynamiteDetonatedVisualState();
	void PlayDynamiteExplosionLocal(const FVector& BlastOrigin);
	void EnsureRoomHazardVolume();
	void StartToxicGasVisuals();
	void PushToxicGasOriginWindow();
	void UpdateToxicGasVisuals(float DeltaSeconds);
	void UpdateToxicGasHazardAuthority(float DeltaSeconds);

	void RefreshEerieMirrorVisuals(bool bJustShattered = false);
	void RefreshWanderingWatcherVisuals();
	void RefreshEerieGlowDeadTreeVisuals();
	void RefreshGhostRoseVisuals();
	void ClearWanderingWatcherAppearance();
	void TickWanderingWatcherWander(float DeltaSeconds);
	void PickNextWanderingWatcherWaypointAuthority();
	FVector GetWanderingWatcherWorldLocation() const;
	AChainWatcherMonster* SpawnWanderingWatcherCombatant(APawn* PlayerPawn, bool bFrenzied, bool bAmbushDebuffed, APlayerController* TriggerPC);
	void HandleWanderingWatcherDefeated(AChainWatcherMonster* DefeatedWatcher, AController* Killer, bool bAwardModBlueprint, APlayerController* TriggerPC);
	void RefreshVisualAssets();
	void ApplyLidRollDegrees(float RollDeg);
	static float EvaluateWeightedChestOpenRoll(float ElapsedSec);
	bool IsCompletedInModel(const APlayerController* PC) const;
	FString BuildPlayerCompletionKey(const APlayerController* PC) const;
	int32 SpawnAmbushSquad(APawn* PlayerPawn, bool bEliteForeman = false, bool bLightSquad = false, bool bOreSpiderSquad = false, bool bResearcherSquad = false);
	/** Demon Statue refusal («拒绝契约») forced encounter: 2 miners that seal the room until cleared. */
	TArray<AActor*> SpawnDemonRefusalSquad(APawn* PlayerPawn);
	AMirrorPhantomBoss* SpawnMirrorPhantomBoss(APawn* PlayerPawn);
	bool FindClearAmbushSpot(
		const FVector& Candidate,
		const APawn* PlayerPawn,
		const TArray<FVector>& UsedSpots,
		FVector& OutFloorPos,
		float CapsuleRadius = 34.f,
		float CapsuleHalfHeight = 90.f,
		float MaxDeltaZCm = 125.f,
		float MaxWalkPathCm = 1950.f,
		const FVector* OverridePlayerPos = nullptr) const;
	bool PickAmbushSpotForMember(
		bool bPreferBackSpot,
		float CapsuleRadius,
		float CapsuleHalfHeight,
		const APawn* PlayerPawn,
		const TArray<FVector>& UsedSpots,
		FVector& OutFloorPos,
		FString& OutSourceTag,
		const FVector* OverridePlayerPos = nullptr) const;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USceneComponent> SceneRoot;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PropMesh;

	/** Planar gothic mirror glass pane (or shattered shards after Option 2) for universal event eerieMirror (Non-Nanite, Warehouse.SkipOutline, skipped on Dedicated Server). */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> EerieMirrorGlassMesh;

	/** Proximity-gated ultra-low-cost ShowOnly player silhouette reflection driver for eerieMirror (zero Tick/RT on Dedicated Server or non-mirror events). */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UEerieMirrorReflectionComponent> EerieMirrorReflection;

	/** Rear barrel hinge pivot attached to PropMesh at exact local pin axis (0, -50.2, 79.4). */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USceneComponent> LidHinge;

	/** Vaulted Mystery Chest lid attached to LidHinge; hidden for non-hinged props like supplyPile. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PropLidMesh;

	/** Secondary translucent water pool surface for karstMineralSpring (Warehouse.SkipOutline, NoCollision, skipped on Dedicated Server). */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> SpringWaterMesh;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> BeaconPillarMesh;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UPointLightComponent> BeaconGlowLight;

	/** Moving room-wander pivot, query capsule, cloth-free eyeless preview mesh & lantern bounce light for 「游荡的观者 (wanderingWatcher)」. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USceneComponent> WanderingWatcherRoot;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UCapsuleComponent> WanderingWatcherCapsule;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USkeletalMeshComponent> WanderingWatcherMesh;

	UPROPERTY(Transient, VisibleAnywhere, Category = "Components")
	TObjectPtr<UPointLightComponent> WanderingWatcherLanternLight;

	bool bWanderingWatcherAppearanceApplied = false;
	bool bWanderingWatcherAnimPlayingWalk = false;
	FVector WanderingWatcherTargetOffset = FVector::ZeroVector;
	float WanderingWatcherPauseRemaining = 0.9f;
	bool bWanderingWatcherHasTarget = false;
	bool bWanderingWatcherRewardAwarded = false;

	/** Local visual lock ensuring golden VFX can never be re-enabled once extinguished after interaction. */
	bool bBeaconSuppressed = false;

	/** Local one-shot guard preventing duplicate detonation VFX/SFX playback on listen server or client. */
	bool bPlayedDynamiteExplosionVFX = false;

	/** Articulated chest lid animation state (Tick enabled ONLY during the 0.95s open swing!). */
	bool bChestOpenedVisual = false;
	bool bAnimatingChestOpen = false;
	float ChestOpenElapsed = 0.f;

	/** Candidate room floor anchors passed from generator for safe ambush placement. */
	TArray<FVector> AmbushSpawnAnchors;

	/** Spawned ambush monsters tracked so EndPlay/ClearGenerated leaves zero orphans. */
	TArray<TWeakObjectPtr<AActor>> SpawnedAmbushMonsters;

	/** Runtime completion registry keyed per player identity. */
	TSet<FString> CompletedPlayerKeys;

	/** Replicated room interior oriented box & floor-snapped walkable emitter points for room-matched toxic gas coverage. */
	UPROPERTY(Replicated)
	bool bHasRoomHazardVolume = false;

	UPROPERTY(Replicated)
	FVector_NetQuantize RoomHazardCenter = FVector::ZeroVector;

	UPROPERTY(Replicated)
	FRotator RoomHazardRotation = FRotator::ZeroRotator;

	UPROPERTY(Replicated)
	FVector_NetQuantize RoomHazardHalfExtent = FVector(650.f, 550.f, 260.f);

	UPROPERTY(Replicated)
	TArray<FVector_NetQuantize> RoomGasEmitterPoints;

	UPROPERTY(Replicated)
	float RoomGasPuffRadiusCm = 460.f;

	/** Active room-wide green toxic gas Niagara component (null on NM_DedicatedServer). */
	UPROPERTY(Transient)
	TObjectPtr<UNiagaraComponent> ToxicGasNiagara;

	/** Active live campfire Niagara embers/sparks inside minersRationCache stone firepit (null on NM_DedicatedServer). */
	UPROPERTY(Transient)
	TObjectPtr<UNiagaraComponent> CampfireNiagara;

	/** Layered 3D raymarched volumetric campfire flames (SM_HearthFlameVolume, null on NM_DedicatedServer). */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> CampfireFlameVolumes;

	/** Warm natural-falloff hearth point light (k=8.0, CastShadows=false) for minersRationCache (null on Dedicated Server). */
	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> CampfireHearthLight;

	/** Soft localized stalactite drip ambience for karstMineralSpring (null on Dedicated Server & editor preview). */
	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> SpringAudioComp;

	/** Lazily created client-only cyan cavity light & additive wisp motes for HedgeMaze Gold Event #7 「诡异的幽光枯树 (eerieGlowDeadTree)」 (never allocated on Dedicated Server or other events). */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> EgtWispMotesMesh;

	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> EgtCavityGlowLight;

	/** Client-only swaying chains & bells (pivot = hanging point) + their damped-pendulum driver for eerieGlowDeadTree. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> EgtHangingParts;

	UPROPERTY(Transient)
	TObjectPtr<class UDungeonHangingSwayComponent> EgtHangingSway;

	/** Lazily created client-only cyan bloom lights & petal motes for HedgeMaze Gold Event #8 「幽灵蔷薇 (ghostRose)」 (never allocated on Dedicated Server or other events). */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> GrsPetalMotesMesh;

	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> GrsBloomLightUpper;

	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> GrsBloomLightLower;

	/** Height-map soil mound burying the ghost rose roots (approved nursery soil material, walkable complex collision; all net modes). */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> GrsSoilMoundMesh;

	float ToxicGasElapsedSec = 0.f;
	float ToxicGasOriginSwapAccum = 0.f;
	float ToxicGasBudgetAccum = 0.f;
	int32 ToxicGasOriginCursor = 0;

	bool bResolvingChoice = false;

	/** Server-authoritative player dwell seconds inside the contaminated room (+1 poison stack per 0.5s). */
	TMap<TWeakObjectPtr<APawn>, float> ToxicGasExposureSeconds;
};
