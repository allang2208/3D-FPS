#pragma once

#include "CoreMinimal.h"
#include "Animation/PoseSnapshot.h"
#include "GameFramework/Character.h"
#include "MonsterCoreStats.h"
#include "MonsterRagdollPhysics.h"
#include "BlueCrystalKnight.generated.h"

class ABlueCrystalSeveredHand;
class ABlueCrystalVolleyAttack;
class ADungeonRandomEventNode;
class UAnimSequence;
class UArcaneGlassShieldComponent;
class UBeiweiSwordTrailComponent;
class UBlueCrystalKnightAnimInstance;
class UBoxComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMonsterCombatComponent;
class UOathJudgmentVisualComponent;
class UPhysicsAsset;
class UPointLightComponent;
class USkeletalMesh;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

UENUM()
enum class EBlueCrystalKnightState : uint8
{
    Idle            = 0,
    Chase           = 1,
    Returning       = 2,
    BasicSlash      = 3,
    JudgmentCharge  = 4,
    JudgmentThrust  = 5,
    CrystalVolley   = 6,
    GreatWhirlwind  = 7,
    Phase2ArmRip    = 8,
    HitReaction     = 9,
    Dead            = 10,
    KneelSurrender  = 11,
};

USTRUCT()
struct FKnightActionCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() uint8 ActionState = 0;
    UPROPERTY() double StartServerTime = -1.0;
};

/**
 * Boss 「侵蚀骑士·Анна」 (ABlueCrystalKnight — Lv8 Boss):
 * - Female 苍穹秘典重铠 (ArcaneTemplarSet20261202 / Kaitlin) consumed by Scheme B sapphire crystal corruption
 *   on exact SK_Kaitlin_Base_Skeleton (100% native player animation reuse!).
 * - Wields the exact 6-mod Highland Greatsword (棱脊穿甲刃 + 大马士革钢 + 誓约符文 + 风誓翼锋护手 +
 *   长柄双手 + 风誓轻量配重锤) overgrown with midnight-sapphire Magic Crystal corruption, applying all 6
 *   modification combat traits!
 * - 6 Core Mechanics:
 *     1) Player Walk / Sprint / single Basic Slash (NO combo chain).
 *     2) 裁决重击 (Judgment Thrust): Walk-only movement while charging -> substantial forward lunge thrust
 *        with Oath Judgment (+15% heavy × +35% Judgment, 90% armor pen, +50% poise break); Colab HY-Motion slot.
 *     3) 魔晶锥 (Magic Crystal Volley — Magic Damage): Player spell-cast animation, distributes 7/9 sapphire
 *        crystals overhead and launches all at once (一齐发射!).
 *     4) 魔晶护盾 (Magic Crystal Shield — Passive Shield + Break Explosion): Displayed on Monster Shield Bar UI
 *        mirroring Player bottom-left status bar rules; naturally regenerates after non-hit window; explodes 360°
 *        on break dealing Magic AoE + 5s Slow, reusing Researcher's ResonancePulse VFX (ABlueCrystalPulseBurstVFX).
 *     5) 大旋风 (Great Whirlwind — Physical AoE): Reuses player Great Whirlwind animation with glowing blue
 *        magic crystal sword trail; applies 2.0s Knockdown (1P/3P UPlayerKnockdownComponent) + Knockback.
 *     6) 50% HP Phase 2: Plants greatsword in the ground, rips off heavily corrupted left arm -> Attack +25%,
 *        Move Speed +15%, single-handed sword stance, spawns floating 「被侵蚀的左手」 (ABlueCrystalSeveredHand)
 *        whose floating punches stack uncapped 5.0s Magic Vulnerability!
 * - Hybrid Soft-Body Armored Ragdoll + Exploding Rigid-Body Sapphire Crystal Chunks on death (zero server cost).
 * - F6 Developer Spawn Panel & Monster Codex ONLY (never dungeon random pools).
 */
UCLASS(Blueprintable)
class FPSGAME_API ABlueCrystalKnight : public ACharacter
{
    GENERATED_BODY()
public:
    ABlueCrystalKnight(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* Instigator, AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    /** Editor authoring: builds 19-body Soft-Body Armored Humanoid Chaos PhysicsAsset for SK_BlueCrystalKnight. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Authoring")
    static bool PrepareKnightPhysics(USkeletalMesh* InMesh, bool bApply = true);

    /** Debug/QA hook: immediately triggers Anna's Researcher-style pre-ragdoll fracture -> live Chaos hybrid death. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Debug")
    void TriggerHybridDeathRagdollImmediate();

    /** Debug/QA hook: severs left arm visually (Phase 2 state) then triggers full death sequence to verify Phase 2 collapse. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Debug")
    void TriggerHybridDeathPhase2Immediate();

    /** Debug/QA hook: immediately triggers Phase 2 Arm-Rip & Sky-Throw sequence (5.00s). */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Debug")
    void TriggerPhase2ArmRipImmediate();

    /** Debug/QA hook: immediately triggers Great Whirlwind (大旋风) for headless D3D12 golden trail QA. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Debug")
    void TriggerGreatWhirlwindImmediate();

    /** Broken Crystal Dagger Event #12 (Option 1): enters trial duel mode; stops combat at 50% HP and kneels for dialogue. */
    void ConfigureForBrokenDaggerTrial(ADungeonRandomEventNode* InSourceNode);

    /** Final Boss Arena (Option 1 completed): converts Knight into a full-stat Player Ally fighting alongside players against the Boss! */
    void ConfigureAsPlayerAlly(APawn* InitialBossTarget);

    /** Smoothly dissolves & fades out Knight + greatsword + aura (dither dissolve, zero Dedicated Server cost) then destroys actor. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Quest")
    void BeginArcaneFadeOut(float DurationSec = 2.05f);

    /** Debug/QA hook: immediately drops Anna into her single-knee surrender pose beside her planted greatsword. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Debug")
    void TriggerTrialKneelImmediate();

    /** Debug/QA hook: ensures skeletal mesh/sword loaded and steps kneel animation + arcane fade offline for headless D3D12 QA. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalKnight|Debug")
    void StepQuestVisualsForQA(float ElapsedSec = 0.75f);

    bool IsPlayerAlly() const { return bPlayerAlly; }
    bool IsKneelingSurrender() const { return State == EBlueCrystalKnightState::KneelSurrender; }
    bool IsArcaneFadingOut() const { return bArcaneFadingOut; }
    bool IsHostileTarget(const AActor* Candidate) const;

    // UMonsterCombatComponent integration API
    bool IsDead() const { return State == EBlueCrystalKnightState::Dead || Health <= 0.f; }
    bool IsBusy() const;
    bool CanAttackTarget(APawn* Victim) const;
    bool TryStartAttack(APawn* Victim);
    void SetLocomotion(bool bMoving, bool bReturning);
    void SetCombatTarget(APawn* Target) { CombatTarget = Target; }
    APawn* GetActiveCombatTarget() const { return CombatTarget.Get(); }
    APawn* GetAllyBossTarget() const { return AllyBossTarget.Get(); }
    void InterruptCurrentAttack(float StunSeconds);
    void PlayHitReaction(float Duration);
    void ReachedHome();

    // Shared UHumanoidRagdollBudget interface
    int32 SimulatedBodyCount() const;
    bool CanReleaseCorpseBudget() const;
    void FreezeForBudget();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight") TObjectPtr<UMonsterCombatComponent> Combat;

    // ── Core Boss Stats ──────────────────────────────────────────────────────
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Stats") int32 Level = 8;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Stats") EMonsterRank Rank = EMonsterRank::Boss;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Stats") float MaxHealth = 4200.f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_Vitals, Category="BlueCrystalKnight|Stats") float Health = 4200.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Stats") int32 ExperienceReward = 320;

    // Skill 4: Magic Crystal Shield (魔晶护盾)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Shield") float MaxShield = 840.f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_Vitals, Category="BlueCrystalKnight|Shield") float CurrentShield = 840.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Shield", meta=(Units="s")) float ShieldRegenDelay = 6.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Shield", meta=(Units="s")) float ShieldBreakRebuildDelay = 14.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Shield") float ShieldRegenPerSecond = 84.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Shield") float ShieldBreakDamage = 88.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Shield", meta=(Units="cm")) float ShieldBreakRadius = 550.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Shield", meta=(Units="s")) float ShieldBreakSlowSeconds = 5.0f;

    // Locomotion & AI Ranges (+25% stature 1.40x -> Froude biomechanics compromise speed +10~13% vs player 337.5/525!)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Movement") float WalkSpeed = 265.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Movement") float SprintSpeed = 515.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Movement") float SprintDistanceThreshold = 620.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|AI") float AggroRange = 2500.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|AI") float LeashRange = 4800.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|AI") float StopRange = 305.f;

    // Combat Damage & Highland 6-Mod Effects (model-matched to +25% Boss stature 1.40x + 175 cm Long-Grip Highland Greatsword!)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float BaseAttackDamage = 48.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float BasicSlashRange = 420.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float BasicSlashHitReach = 485.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float JudgmentChargeSeconds = 1.05f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float JudgmentLungeSpeed = 2260.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float JudgmentTriggerMaxRange = 1280.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float JudgmentCooldown = 8.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float CrystalVolleyCooldown = 9.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float CrystalVolleyDamage = 26.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float WhirlwindCooldown = 11.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float WhirlwindRadius = 455.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float WhirlwindDamage = 44.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Combat") float WhirlwindKnockdownSeconds = 2.0f;

    // Phase 2 (50% HP: Attack +25%, Move Speed +15%, Single-Handed + Severed Left Hand)
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_Phase2, Category="BlueCrystalKnight|Phase2") bool bPhase2 = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Phase2") float Phase2AttackMultiplier = 1.25f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="BlueCrystalKnight|Phase2") float Phase2SpeedMultiplier = 1.15f;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_State, Category="BlueCrystalKnight|State") EBlueCrystalKnightState State = EBlueCrystalKnightState::Idle;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_PlayerAlly, Category="BlueCrystalKnight|Quest") bool bPlayerAlly = false;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_ArcaneFadingOut, Category="BlueCrystalKnight|Quest") bool bArcaneFadingOut = false;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|AI") FVector HomeLocation = FVector::ZeroVector;

    // ── Equipment & VFX Components ───────────────────────────────────────────
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|Weapon") TObjectPtr<UStaticMeshComponent> SwordBladeMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|Weapon") TObjectPtr<UStaticMeshComponent> SwordGuardMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|Weapon") TObjectPtr<UStaticMeshComponent> SwordGripMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|Weapon") TObjectPtr<UStaticMeshComponent> SwordPommelMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|Weapon") TObjectPtr<UStaticMeshComponent> SwordCorruptionMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|Phase2") TObjectPtr<UStaticMeshComponent> LeftArmStumpMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|Phase2") TObjectPtr<USkeletalMeshComponent> CarriedSeveredArmMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|VFX") TObjectPtr<UBeiweiSwordTrailComponent> SwordTrail;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|VFX") TObjectPtr<UBeiweiSwordTrailComponent> WhirlwindOuterTrail;
    UPROPERTY(Transient) TObjectPtr<UOathJudgmentVisualComponent> OathJudgmentFX;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|VFX") TObjectPtr<UPointLightComponent> CrystalAuraLight;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|VFX") TObjectPtr<UInstancedStaticMeshComponent> CrystalMotesISM;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BlueCrystalKnight|VFX") TObjectPtr<UArcaneGlassShieldComponent> PassiveShieldFX;

    // ── Animation Assets (Native SK_Kaitlin_Base_Skeleton!) ──────────────────
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Assets") TObjectPtr<USkeletalMesh> KnightMeshAsset;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> SprintClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> BasicSlashClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> JudgmentThrustClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> SpellGatherClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> SpellReleaseClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> WhirlwindStartClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> WhirlwindLoopClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> WhirlwindEndClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> Phase2ArmRipClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> HitClip;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Animation") TObjectPtr<UAnimSequence> DeathClip;

    // Audio (Player Two-Handed Greatsword swing/attack/hit + User's CrystalVolley cast + Oath/Shield/Death!)
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> SwordSwingSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> SwordAttackLayerSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> SwordHitSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> CrystalVolleyCastSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> OathReadySound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> OathImpactSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> ShieldBreakSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> IceImpactSound;
    UPROPERTY(EditDefaultsOnly, Category="BlueCrystalKnight|Audio") TObjectPtr<USoundBase> DeathShatterSound;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> SwordAudioAttenuation;

private:
    EBlueCrystalKnightState SelectReadyAttack(APawn* Victim) const;
    void EnsureAssetsLoaded();
    void ReconcileReplicatedStateOnBeginPlay();
    void AttachCorruptedHighlandSword();
    void ApplySwordHandTransform();
    void PlantSwordInGround(bool bPlant);
    void PlantSwordBesideKneel(bool bPlant);
    void EnterTrialKneelSurrender();
    void StartArcaneFadeVisualsLocal(float DurationSec);
    void TickArcaneFadeVisuals(float DeltaSeconds);
    void SetPhase2TransitionImmunity(bool bActive);
    void ApplyPhase2VisualSever();
    void ClearWhirlwindTrailsLocal();
    void SpawnSeveredLeftHandServer();
    void TriggerShieldBreakExplosion();
    void EnterDeath();
    void BeginDeathPresentationLocal();
    void StartHybridDeathRagdollLocal();
    float ComputeTorsoVerticality(float& OutPelvisAboveFloor, float& OutHeadAboveFloor) const;
    void CheckFreezeHybridRagdoll();
    void FreezeHybridRagdollPose(bool bFromPhysics);
    void ReleaseHybridRagdollBudget();
    void SpawnRigidCrystalDeathShardsLocal();
    void ReleaseSwordDropLocal();
    USoundAttenuation* GetSwordAttenuation();
    void PlayPlayerGreatswordSwingAudioLocal(bool bHeavyThrust, float VolumeScale = 1.f, float PitchScale = 1.f);

    void TickShieldRegeneration(float DeltaSeconds);
    void TickActiveSkill(float DeltaSeconds);
    void TickPresentation(float DeltaSeconds);
    void UpdateSkirtClothBudget(float DeltaSeconds, bool bForce = false);
    void DisableSkirtClothImmediately();
    void InitCrystalAuraVFXLocal();
    void TickCrystalAuraVFXLocal(float DeltaSeconds);
    void FacePointSmooth(const FVector& WorldTarget, float DeltaSeconds, float MaxYawDegPerSec);
    void FaceTargetSmooth(float DeltaSeconds, float MaxYawDegPerSec);
    void UpdateMovementSpeed(float DeltaSeconds = 0.f);

    // Skill execution helpers (server-authoritative)
    void StartSkill(EBlueCrystalKnightState NewSkill);
    float ComputeModifiedSwordDamage(float BaseMult, bool bJudgmentThrust, bool& OutCrit) const;
    void PerformSwordArcSweep(float RadiusCM, float HalfAngleDeg, float DamageMult, bool bJudgmentThrust, bool bApplyWhirlwindKnockdown);

    UFUNCTION() void OnRep_State();
    UFUNCTION() void OnRep_Vitals();
    UFUNCTION() void OnRep_Phase2();
    UFUNCTION() void OnRep_ActionCue();
    UFUNCTION() void OnRep_PlayerAlly();
    UFUNCTION() void OnRep_ArcaneFadingOut();
    UFUNCTION(NetMulticast, Unreliable) void MulticastShieldHitFX(FVector_NetQuantizeNormal LocalImpactDir, float Intensity);
    UFUNCTION(NetMulticast, Reliable) void MulticastShieldBreakFX(FVector_NetQuantize Origin, FVector_NetQuantizeNormal BreakDir);
    UFUNCTION(NetMulticast, Reliable) void MulticastPhase2ArmRipFX(FVector_NetQuantize TearPos);
    UFUNCTION(NetMulticast, Unreliable) void MulticastArmThrowReleaseFX(FVector_NetQuantize ReleasePos, FVector_NetQuantizeNormal TossDir);
    UFUNCTION(NetMulticast, Unreliable) void MulticastSwordPullOutFX(FVector_NetQuantize GroundPos);
    UFUNCTION(NetMulticast, Unreliable) void MulticastOathChime(bool bImpact, FVector_NetQuantize Pos);
    UFUNCTION(NetMulticast, Unreliable) void MulticastSwordHitAudio(FVector_NetQuantize Pos, bool bHeavy);

    UPROPERTY(ReplicatedUsing=OnRep_ActionCue) FKnightActionCue NetActionCue;
    // Assignment survives a temporary clearing of the AI's current target.
    TWeakObjectPtr<APawn> AllyBossTarget;
    TWeakObjectPtr<APawn> CombatTarget;
    TWeakObjectPtr<ABlueCrystalSeveredHand> SpawnedLeftHand;
    TWeakObjectPtr<ABlueCrystalVolleyAttack> ActiveVolleyAttack;
    TWeakObjectPtr<ADungeonRandomEventNode> SourceDaggerEventNode;
    TSet<TWeakObjectPtr<AActor>> ActiveSkillHitActors;

    float ActionElapsed = 0.f;
    float StridePhase = 0.f;
    float SmoothedGroundSpeed = 0.f;
    float SmoothedMoveAlpha = 0.f;
    float SmoothedSprintAlpha = 0.f;
    FVector PrevTickLocation = FVector::ZeroVector;
    bool bHasPrevTickLocation = false;
    bool bWantsSprint = false;
    FVector JudgmentLungeDir = FVector::ForwardVector;
    bool bJudgmentLungeBlocked = false;
    FVector BasicSlashLungeDir = FVector::ForwardVector;
    float BasicSlashLungeAppliedCM = 0.f;
    float BasicSlashLungeTargetCM = 0.f;
    bool bBasicSlashLungeLocked = false;
    bool bLocalSwingAudioPlayed = false;
    bool bLocalSecondSwingAudioPlayed = false;
    double OathChargeStartLocal = -100.0;
    double OathReleaseLocal = -100.0;
    double OathImpactLocal = -100.0;
    FVector OathImpactPointLocal = FVector::ZeroVector;
    EBlueCrystalKnightState LastPresentedState = EBlueCrystalKnightState::Idle;
    float HitReactionRemaining = 0.f;
    float TimeSinceLastDamaged = 100.f;
    float ShieldBreakCooldownRemaining = 0.f;
    double LastShieldHitRpcTime = -10.0;
    FVector LastShieldHitLocalDir = FVector::ForwardVector;
    float GaleSwiftUntil = -10.f; // Highland Gale Wing passive (+25% speed for 3s on kill!)
    float WhirlwindBaseYaw = 0.f;
    bool bHadWhirlwindTrailSample = false;
    float PrevWhirlwindSpinYaw = 0.f;
    FVector PrevWhirlwindCenter = FVector::ZeroVector;
    float PrevWhirlwindBladeZ = 0.f;
    double PrevWhirlwindSampleTime = 0.0;
    float JudgmentCooldownRemaining = 2.0f;
    float CrystalVolleyCooldownRemaining = 3.5f;
    float WhirlwindCooldownRemaining = 5.5f;
    float BasicSlashCooldownRemaining = 0.f;

    uint8 LastSeenActionSerial = 0;
    bool bSkillImpactFired = false;
    bool bSkillSecondImpactFired = false;
    bool bOathChimeFired = false;
    bool bArmThrowLaunched = false;
    bool bSwordPullOutFXFired = false;
    bool bPhase2TransitionImmune = false;
    bool bSwordPlanted = false;
    bool bLeftArmSeveredVisual = false;
    bool bDeathPresentationStarted = false;
    bool bPreRagdollDeathAnimActive = false;
    bool bDeathRagdollActive = false;
    bool bDeathRagdollFrozen = false;
    bool bHybridBudgetOwned = false;
    float DeathRagdollElapsed = 0.f;
    float DeathSettleRamp = 0.f;
    float DeathFloorZ = 0.f;
    bool bHasDeathFloorZ = false;
    FVector DeathToppleDir = FVector::BackwardVector;
    int32 HybridFreezeChecks = 0;
    FTimerHandle HybridRagdollTimer;
    FMonsterRagdollHandoff HybridHandoff;
    FMonsterMuscleDecayState HybridMuscleDecay;
    UPROPERTY(Transient) FPoseSnapshot FrozenCorpsePose;
    bool bHasSavedSwordAttach = false;
    FTransform SavedSwordRelTransform = FTransform::Identity;
    float AuraClock = 0.f;
    bool bAuraVFXInitialized = false;
    TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> CrystalGlowMIDs;
    UPROPERTY(Transient) TObjectPtr<UBoxComponent> SwordDropProxyBox;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> HiddenMaskMaterial;
    bool bAssetsLoaded = false;

    // Broken Crystal Dagger questline trial & arcane fade-out state
    bool bBrokenDaggerTrialMode = false;
    bool bTrialSurrenderTriggered = false;
    float TrialDialogueDelayRemaining = -1.f;
    bool bFadeVisualsStarted = false;
    bool bSkirtClothActive = false;
    bool bSkirtClothPermanentlyDisabled = false;
    float NextSkirtClothCheckAt = 0.f;
    float ArcaneFadeElapsed = 0.f;
    UPROPERTY(Replicated) float ArcaneFadeDuration = 2.05f;
    UPROPERTY(Replicated) double ArcaneFadeStartedAt = -1.0;
    double KeepsakeClock() const;
    TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> ArcaneFadeMIDs;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ArcaneFadeLight;
};
