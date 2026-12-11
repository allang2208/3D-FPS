#pragma once

#include "CoreMinimal.h"
#include "UnknownHumanoid.h"
#include "../Characters/FPSFaceCustomizationTypes.h"
#include "MirrorPhantomBoss.generated.h"

class UGroomComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMeshComponent;

UENUM()
enum class EMirrorMartialSkill : uint8
{
	None = 0,
	ShadowStepSlash = 1,
	Whirlwind = 2,
	LeapStrike = 3
};

/** Replicated single weapon-bar loadout slot cloned directly from the initiating player's Slot 1 (Cell 6/8) or Slot 2 (Cell 9/11). */
USTRUCT()
struct FMirrorPhantomWeaponSlot
{
	GENERATED_BODY()

	UPROPERTY()
	bool bValid = false;

	UPROPERTY()
	EUnknownRole Role = EUnknownRole::Melee;

	/** Main-hand item definition ID (empty if unarmed or offhand-only spellbook). */
	UPROPERTY()
	FString WeaponDef;

	/** Serialized item JSON payload (preserves player's gunsmith attachments, modular parts, affixes, craft quality). */
	UPROPERTY()
	FString WeaponData;

	/** Paired offhand item definition ID (spellbook / dual-blade / shield / offhand pistol). */
	UPROPERTY()
	FString OffhandDef;

	UPROPERTY()
	FString OffhandData;

	/** Cached weaponType string (e.g. "sniper", "shotgun", "rifle", "pistol", "bow", "staff", "twoHandedSword", "twoHandedBlunt", "oneHandedBlade"). */
	UPROPERTY()
	FName WeaponType = NAME_None;

	/** True when this slot carries an offhand spellbook alongside a non-staff mainhand (hybrid spellsword). */
	UPROPERTY()
	bool bHasOffhandSpellbook = false;

	/** True when player had no weapon in either slot (shadow unarmed fallback). */
	UPROPERTY()
	bool bShadowUnarmed = false;
};

/** Replicated player-mirror snapshot driving exact appearance copy, 3x HP Boss identity, and dual weapon-slot swapping. */
USTRUCT()
struct FMirrorPhantomConfig
{
	GENERATED_BODY()

	UPROPERTY()
	bool bConfigured = false;

	UPROPERTY()
	int32 Level = 10;

	UPROPERTY()
	float BossMaxHealth = 600.f;

	UPROPERTY()
	FName Body = TEXT("jason");

	UPROPERTY()
	FName HeadId = TEXT("jason");

	UPROPERTY()
	FName HairId = NAME_None;

	UPROPERTY()
	FFPSFaceCustomization Face;

	UPROPERTY()
	TArray<FFPSBodyOutfitSlot> Outfit;

	UPROPERTY()
	FMirrorPhantomWeaponSlot Slot0;

	UPROPERTY()
	FMirrorPhantomWeaponSlot Slot1;

	UPROPERTY()
	int32 SlotCount = 1;

	UPROPERTY()
	int32 ActiveSlot = 0;

	const FMirrorPhantomWeaponSlot& GetSlot(int32 Index) const { return Index == 1 ? Slot1 : Slot0; }
	FMirrorPhantomWeaponSlot& GetSlotMutable(int32 Index) { return Index == 1 ? Slot1 : Slot0; }
};

/**
 * Boss-tier dungeon event enemy 「镜中虚影」 spawned by smashing the Universal Event Eerie Floor Mirror.
 *
 * Design & Architecture (built cleanly atop AUnknownHumanoid's weapon/magic/bow/tactical AI foundation):
 *  - Visuals: 1:1 copy of the initiating player's body (Jason/Kaitlin), face morphs (40 MFC_*), Groom hair,
 *    equipped armor/outfits, and BOTH weapon slots — fully shaded with M_MirrorPhantom_Shadow (obsidian pitch-black
 *    core + cool smoky ash-grey Fresnel rim + DitherTemporalAA grazing mist fade-out) & M_MirrorPhantom_ShadowHair,
 *    plus spawn materialization (0.85s), hit-impact rim flash, weapon-swap refresh, and death mist dispersal (1.4s).
 *  - Boss Attributes: clones the initiating player's live profile attributes, defenses, crit, speed, armor sets,
 *    and weapon stats with MaxHealth = 3.0x Player MaxHealth, EMonsterRank::Boss, and Boss Toughness Bar (1000).
 *  - Tactical Dual-Slot AI: analyzes live combat range, LOS, ammo pressure, HP (<65% HolyLight self-heal trigger),
 *    and spell/skill cooldowns to dynamically switch between the player's two weapon bars mid-fight, using weapon-
 *    specific tactics (Gun cover/burst, Bow elemental/rain kiting, Magic 13-spell AI filtered to player's learned
 *    spells, Melee gap-closing Boss martial skills: ShadowStepSlash / Whirlwind / LeapStrike).
 *  - Dedicated Server (NM_DedicatedServer): zero MID/material/VFX/Groom allocation; full authority combat & replication.
 */
UCLASS()
class FPSGAME_API AMirrorPhantomBoss : public AUnknownHumanoid
{
	GENERATED_BODY()

public:
	AMirrorPhantomBoss();

	/** Authority-only initialization cloning the initiating player's exact build, appearance, 2 weapon slots, and 3x HP. */
	bool ConfigureFromPlayer(APawn* SourcePlayer);

	virtual FText GetDisplayNameText() const override { return FText::FromString(TEXT("镜中虚影")); }
	virtual void CoreStats(FMonsterCoreStats& Out) const override;
	virtual bool CanAttack(APawn* Target) const override;
	virtual bool StartAttack(APawn* Target) override;
	virtual void Pursue(AMonsterAIController& AI, APawn* Visible, FVector LastKnown) override;
	virtual void UpdateTactics(APawn* Target, bool bVisible, FVector LastKnown) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual bool ShouldAutoConfigureOnBeginPlay() const override { return false; }
	virtual bool ShouldUseCustomPresentation() const override { return true; }
	virtual void RefreshCustomPresentation() override;
	virtual bool ShouldAllowBowBackupSwap() const override { return MirrorConfig.SlotCount <= 1; }
	virtual void OnStatsCached() override;
	virtual void OnDamagedHook(float AppliedDamage, bool bKilled) override;
	virtual int32 GetKillExperienceReward() const override { return FMath::Max(180, MirrorConfig.Level * 35); }

private:
	// =========================================================================
	// Authority Gameplay, Dual-Slot Switching & Boss Martial Skills
	// =========================================================================
	static EUnknownRole ClassifyWeaponItem(const FColdSteelItem* MainItem, const FColdSteelItem* OffhandItem, class UGunsmithSystem* Guns, bool& bOutOffhandBook);
	void BuildFallbackShadowSlot(FMirrorPhantomWeaponSlot& OutSlot) const;
	bool SwitchToLoadoutSlot(int32 NewSlot, bool bPlaySwapAction);
	void EvaluateMirrorWeaponSwap(APawn* Target, bool bVisible);
	float ScoreWeaponSlotForSituation(int32 SlotIdx, float Distance, bool bVisible, float ClosingSpeed) const;

	bool CanUseMirrorMartialSkill(APawn* Target, EMirrorMartialSkill& OutSkill) const;
	bool StartMirrorMartialSkill(APawn* Target, EMirrorMartialSkill Skill);
	void TickMirrorMartialSkill(float DeltaSeconds);
	void ExecuteWhirlwindPulse();
	void ExecuteLeapStrikeImpact();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastMirrorSkillCue(EMirrorMartialSkill Skill, FVector_NetQuantize Origin);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastHitFlash();

	// =========================================================================
	// Presentation (MirrorPhantomPresentation.cpp) — Client & Listen Server Only
	// =========================================================================
	UFUNCTION()
	void OnRep_MirrorConfig();

	UFUNCTION()
	void OnRep_ActiveMirrorSlot();

	void StartPhantomAssetPreload();
	void BuildBasePhantomAppearance();
	void RebuildActiveWeaponPresentation();
	void DestroyActiveWeaponVisuals();
	void EnsureShadowMaterialsLoaded();
	void ApplyShadowMaterialsToAllMeshes();
	void UpdateShadowVisualParameters(float DeltaSeconds);

	UPROPERTY(ReplicatedUsing = OnRep_MirrorConfig)
	FMirrorPhantomConfig MirrorConfig;

	UPROPERTY(ReplicatedUsing = OnRep_ActiveMirrorSlot)
	int32 ReplicatedActiveSlot = 0;

	/** Two independent cloned player status models (Slot 0 = Cell 6/8, Slot 1 = Cell 9/11). Authority-only. */
	UPROPERTY(Transient)
	TObjectPtr<UColdSteelStatusModel> SlotSheets[2];

	/** Per-slot saved firearm magazine counts so switching away & back remembers exact remaining rounds! */
	int32 SavedSlotMagazines[2] = { -1, -1 };

	/** Player's learned melee martial skill availability (plus baseline Boss fallback when unarmed/pure-melee). */
	bool bKnowsShadowStep = true;
	bool bKnowsWhirlwind = true;
	bool bKnowsLeapStrike = false;

	/** Tactical dual-slot switching timers. */
	double NextSwapEvalAt = 0.0;
	double NextSwapAllowedAt = 0.0;

	/** Active Boss melee martial skill state. */
	EMirrorMartialSkill ActiveMartialSkill = EMirrorMartialSkill::None;
	double MartialSkillStartedAt = 0.0;
	double MartialSkillEndsAt = 0.0;
	double NextWhirlwindTickAt = 0.0;
	int32 WhirlwindTicksLeft = 0;
	bool bLeapImpactPending = false;
	FVector LeapTargetLoc = FVector::ZeroVector;
	double ShadowStepReadyAt = 0.0;
	double WhirlwindReadyAt = 0.0;
	double LeapStrikeReadyAt = 0.0;
	double HybridSpellReadyAt = 0.0;

	/** Client presentation state (never allocated on Dedicated Server). */
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> ShadowBodyBaseMat;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> ShadowHairBaseMat;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ShadowBodyMID;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ShadowHairMID;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> PhantomHeadMesh;

	UPROPERTY(Transient)
	TObjectPtr<UMeshComponent> PhantomHeadwearMesh;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UGroomComponent>> PhantomGrooms;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> PhantomSpellbookMesh;

	TSharedPtr<FStreamableHandle> PhantomPreloadHandle;
	bool bBaseAppearanceBuilt = false;
	bool bPreloadComplete = false;
	int32 BuiltWeaponSlotIndex = INDEX_NONE;
	int32 LastObservedComponentCount = 0;
	bool bOutfitShadowPending = false;

	/** Materialize (1->0 over 0.85s), hit rim pulse (1->0 over 0.22s), and death dissolve (0->1 over 1.4s). */
	float MaterializeElapsed = 0.f;
	float HitFlashAlpha = 0.f;
	float DeathDissolveElapsed = -1.f;
};
