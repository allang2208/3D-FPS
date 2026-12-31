#pragma once

#include "CoreMinimal.h"
#include "MinerZombie.h"
#include "ChestSerpentElite.generated.h"

class UAnimSequence;
class USkeletalMesh;
class USoundBase;
class UNiagaraSystem;

UENUM(BlueprintType)
enum class EChestSerpentAttackKind : uint8
{
	JawBite   = 0,  // Signature close-range chest lid slam-shut bite (1.15s, contact @ 0.44s)
	LungeBite = 1,  // Mid-range coiled spring lunge + chest snap-shut bite (1.30s, contact @ 0.53s)
	TailSweep = 2,  // Wide sweeping muscular posterior tail cleave (1.25s, contact @ 0.50s)
	GroundSlam = 3, // Closed chest, contact at 0.80 seconds.
};

USTRUCT()
struct FChestSerpentAttackCue
{
	GENERATED_BODY()
	UPROPERTY() uint8 Serial = 0;
	UPROPERTY() EChestSerpentAttackKind Kind = EChestSerpentAttackKind::JawBite;
	UPROPERTY() double StartServerTime = -1.0;
};

/**
 * Lord: 宝箱蛇 (AChestSerpentElite, Lv7 / EMonsterRank::Lord)
 *
 * - Visual Identity: 4.8 m anatomical giant python torso & tail topped with a fanged, hinged iron-bound
 *   treasure chest head (separated upper vaulted palate & lower oral floor with wide-open side fang gaps,
 *   protruding forked tongue, parasitic crimson root collar & chains; Articulated rig SK_ChestSerpent).
 * - Locomotion: 60fps biomechanical Serpenoid lateral undulation (A_ChestSerpent_Slither) & cobra alert sway.
 * - Skill 1 — 闭合啃咬 (JawBite, <= 275 cm, 1.15s, contact 0.40..0.54s):
 *     Flings chest lid wide open, lunges horizontally at torso height, and slams the iron-bound lid shut
 *     like steel jaws (1.25x ATK physical bite + heavy knockback + metallic/wood crunch snap audio).
 * - Skill 2 — 突袭咬合 (LungeBite, 275..520 cm, CD 6.5s, 1.30s, contact 0.50..0.64s):
 *     Coils low and springs forward with swept actor lunge into a crushing chest-close bite (1.50x ATK + 0.85s stun).
 * - Skill 3 — 巨尾横扫 (TailSweep, <= 300 cm, CD 7.5s, 1.25s, contact 0.45..0.64s):
 *     Whips the muscular 3.5 m python body/tail through a wide 220 deg frontal-flank cleave (1.15x ATK + knockback).
 * - GroundSlam: ground contact at 0.80 s, physical shockwave with knockback and 1.5 s stun.
 * - Dedicated-server safe: zero audio/VFX on NM_DedicatedServer, authoritative hit/damage/stun & replicated cues.
 */
UCLASS(Blueprintable)
class FPSGAME_API AChestSerpentElite : public AMinerZombie
{
	GENERATED_BODY()
public:
	AChestSerpentElite(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
    virtual void SpawnDefaultController() override;
    bool IsDisguised() const { return !bRevealed && State != ENurseState::Dead; }
    // Only valid between deferred server spawn and FinishSpawning.
    UFUNCTION(BlueprintCallable, Category="ChestSerpent|Disguise")
    bool PrepareClosedSpawn();
    /** When true (default for HedgeMaze 30% Mimic random event & disguise previews), displays the exact same golden random-event beacon while disguised and extinguishes it immediately on reveal. */
    UFUNCTION(BlueprintCallable, Category="ChestSerpent|Disguise")
    void SetShowEventBeaconWhileDisguised(bool bEnable);
    void OpenDisguise(class APlayerController* PC);

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="ChestSerpent|Disguise") TObjectPtr<class UStaticMeshComponent> DisguiseChest;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> GroundSlamClip;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SlamSealSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SlamSwingSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SlamImpactSound;
    UPROPERTY(EditDefaultsOnly, Category="ChestSerpent|Combat", meta=(ClampMin="100",ClampMax="600")) float SlamRadiusCM = 265.f;
    UPROPERTY(EditDefaultsOnly, Category="ChestSerpent|Combat", meta=(ClampMin="1")) float SlamCooldown = 8.f;
    UPROPERTY(EditDefaultsOnly, Category="ChestSerpent|Combat", meta=(ClampMin="0.1")) float SlamDamageMultiplier = 1.65f;

    bool CanAttackTarget(APawn* Victim) const;
	bool PrepareAttack(APawn* Victim);
	float CombatStoppingRange() const;
	virtual bool CanMinerAttackTarget(APawn* Victim) const override { return CanAttackTarget(Victim); }
	virtual float MinerCombatStoppingRange() const override { return CombatStoppingRange(); }
	virtual bool CanCloseSightToAttack(APawn* Victim) const override { return HasSerpentSight(Victim); }

	/** Editor authoring: builds 17-body CTF_UseSimpleAsComplex combat hit PhysicsAsset on SK_ChestSerpent. */
	UFUNCTION(BlueprintCallable, Category = "ChestSerpent|Authoring")
	static bool PrepareChestSerpentPhysics(USkeletalMesh* InMesh, bool bApply = true);

	// 60fps Non-Humanoid Serpent & Hinged-Chest Animation Suite
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Animation") TObjectPtr<UAnimSequence> JawBiteClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Animation") TObjectPtr<UAnimSequence> LungeBiteClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Animation") TObjectPtr<UAnimSequence> TailSweepClip;

	// Reused Heavy Impact / Crunch Audio (zero extra cooked audio bloat)
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "ChestSerpent|Audio") TObjectPtr<USoundBase> JawSnapSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "ChestSerpent|Audio") TObjectPtr<USoundBase> JawCrunchSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "ChestSerpent|Audio") TObjectPtr<USoundBase> TailWhipSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "ChestSerpent|Audio") TObjectPtr<USoundBase> DeathCollapseSound;

	// Combat Tuning
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "120", Units = "cm")) float JawBiteTriggerRange = 275.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "150", Units = "cm")) float JawBiteReachCM = 315.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "0.5")) float JawBiteDamageMultiplier = 1.20f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "200", Units = "cm")) float LungeBiteMinRange = 275.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "320", Units = "cm")) float LungeBiteMaxRange = 520.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "1.0", Units = "s")) float LungeBiteCooldown = 6.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "0.5")) float LungeBiteDamageMultiplier = 1.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "0.0", Units = "s")) float LungeBiteStunSeconds = 0.85f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "150", Units = "cm")) float TailSweepRange = 305.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "1.0", Units = "s")) float TailSweepCooldown = 7.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChestSerpent|Combat", meta = (ClampMin = "0.5")) float TailSweepDamageMultiplier = 1.10f;

protected:
	virtual void EnsureAssetsLoaded() override;
	virtual void AlignVisual() override;
	virtual void AttachEquipment() override;
	virtual void ConfigureEquipmentLights() override;
	virtual void UpdateEquipmentVisuals(float DeltaSeconds) override;
	virtual void ReleaseEquipmentOnDeath() override;
	virtual bool ShouldMoveActorForPreRagdollDeathGrounding() const override { return false; }

	virtual float GetAttackDuration() const override;
	virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
	virtual void SetAttackAnimationTime(float Seconds) override;
	virtual void ProcessAttackContact(float Previous, float Current) override;
	virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
	virtual void StartDeathPresentation() override;

private:
    UPROPERTY(ReplicatedUsing=OnRep_Revealed) bool bRevealed = false;
    UPROPERTY(ReplicatedUsing=OnRep_Revealed) bool bShowEventBeaconWhileDisguised = true;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> DisguiseBeaconMesh;
    UPROPERTY(Transient) TObjectPtr<class UPointLightComponent> DisguiseBeaconLight;
    UFUNCTION() void OnRep_Revealed();
    void SyncDisguise();
    virtual void ApplyEmergePresentation() override;
    void StepRevealCues(float Elapsed);
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> RevealSmoke;
    uint8 RevealCueMask = 0;
    void Reveal(APawn* Source);
    bool FindSlamGround(FVector Forward,FHitResult& Floor) const;
    bool CanGroundSlam(APawn* Victim) const;
    void ExecuteGroundSlam();
    void PlaySlamWindup(float Seconds);
    UFUNCTION(NetMulticast,Reliable) void MulticastSlamImpact(FVector_NetQuantize Origin,FVector_NetQuantizeNormal Normal,
        float Radius, double ServerTime, uint8 Serial);
    double NextSlamAt = 0.;
    double LastImpactTime = -1.;
    uint8 LastSlamSerial = 0;
    uint8 WindupSerial = 0;
    uint8 WindupMask = 0;
    bool HasSerpentSight(const APawn* Victim) const;
	bool CanJawBiteTarget(APawn* Victim) const;
	bool CanLungeBiteTarget(APawn* Victim) const;
	bool CanTailSweepTarget(APawn* Victim) const;
	UAnimSequence* GetClipForKind(EChestSerpentAttackKind Kind) const;
	void ExecuteJawBiteDamage(bool bIsLunge);
	void ExecuteTailSweepDamage();
	void FaceAimPoint(const FVector& WorldPoint, float DeltaSeconds, float TurnRateDeg);

	UFUNCTION() void OnRep_AttackCue();
	UFUNCTION(NetMulticast, Unreliable) void MulticastAttackCueFX(EChestSerpentAttackKind Kind, FVector_NetQuantize Origin, double ServerTime, uint8 Serial);

	UPROPERTY(ReplicatedUsing = OnRep_AttackCue) FChestSerpentAttackCue AttackCue;

	TWeakObjectPtr<APawn> LockedAttackTarget;
	EChestSerpentAttackKind ActiveAttackKind = EChestSerpentAttackKind::JawBite;
	uint8 HandledCueSerial = 0;
    double HandledCueStart = -1.;
    double LastBiteOrSweepSound = -1.;
    uint8 LastBiteOrSweepSerial = 0;
    bool bNeedRevealReconcile = false;
	FVector LockedLungeDir = FVector::ForwardVector;
	float ActiveLungeTargetCM = 0.f;
	float ActiveLungeAppliedCM = 0.f;
	double NextLungeBiteAt = 0.0;
	double NextTailSweepAt = 0.0;
	int32 ConsecutiveJawBites = 0;
	bool bActiveAttackHitDone = false;
	bool bActiveAttackAudioPlayed = false;
	bool bDeathAudioPlayed = false;
};
