#pragma once

#include "CoreMinimal.h"
#include "Animation/PoseSnapshot.h"
#include "MinerZombie.h"
#include "MonsterRagdollPhysics.h"
#include "BlueCrystalResearcher.generated.h"

class UAnimSequence;
class UDynamicMeshComponent;
class UMaterialInterface;
class UNiagaraComponent;
class USkeletalMesh;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

UENUM()
enum class EResearcherSkillKind : uint8
{
    NeedleVolley   = 0,
    VeinErupt      = 1,
    ResonancePulse = 2,
};

USTRUCT()
struct FResearcherAttackCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() uint8 SkillKind = 0;
    UPROPERTY() double StartServerTime = -1.0;
};

/**
 * Blue Crystal Symbiont Researcher (蓝晶受控研究员, Lv6 Elite Caster):
 * - Former quarry geological researcher whose head has been completely replaced by a towering faceted deep
 *   midnight-sapphire monolith & crown spires (zero human head model) and whose mind is fully hijacked by the ore.
 * - Derived from scaled 1.12x male youth humanoid armature (70-bone SK_BlueCrystalResearcher: 64 core bones +
 *   4 shatterable head-crystal sub-bones CrystalHead_{Core,SpireL,SpireR,CrownB} + CoatTail_{L,R}).
 * - Bare-handed crystal symbiont kit (zero staff, zero point/spot lights):
 *     1) Needle Volley (240..1650 cm, CD 4.8s, 1.60s clip): levitates 3 sapphire needles beside left crystal hand
 *        and fires them sequentially @ 0.72s / 0.92s / 1.12s (0.78x ATK each, magic icicle shatter SFX/VFX).
 *     2) Vein Erupt (260..1450 cm, CD 7.2s, 1.75s clip, slam @ 0.90s): right zombie arm slams downward, triggering
 *        a cascading line of 4 Absolute-Zero-inspired cryo sigil/inward-mist windups -> sculpted blue-crystal spire
 *        eruptions (SM_AZ_GlacierSpire + SM_AZ_IceFangCluster in sapphire crystal mat; 1.35x ATK, R=135 cm, upward
 *        launch + 5s Slow debuff + S_IceImpact shatter).
 *     3) Resonance Pulse (<= 360 cm anti-melee defense, CD 7.5s, 1.45s clip, burst @ 0.70s): tight coil with inward
 *        cryo suction -> violent open-arm crown burst unleashing high-impact 360-deg radial flying-shard explosion
 *        (R=380 cm, 1.15x ATK, strong knockback + 5s Slow + 5-stack Bleeding debuff, custom ResonancePulse SFX, zero friendly fire).
 * - Death Sequence (A_CrystalResearcher_Death, 1.50s): 4-piece crystal head detonates outward while the headless
 *   corpse collapses flat backward onto the cavern floor. Zero humanoid ragdoll, zero dedicated-server VFX/audio cost.
 */
UCLASS(Blueprintable)
class FPSGAME_API ABlueCrystalResearcher : public AMinerZombie
{
    GENERATED_BODY()
public:
    ABlueCrystalResearcher(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    bool CanAttackTarget(APawn* Victim) const;
    bool PrepareAttack(APawn* Victim);
    float CombatStoppingRange() const;
    virtual bool CanMinerAttackTarget(APawn* Victim) const override { return CanAttackTarget(Victim); }
    virtual float MinerCombatStoppingRange() const override { return CombatStoppingRange(); }
    virtual bool CanCloseSightToAttack(APawn* Victim) const override { return HasClearSight(Victim); }

    /** Editor authoring: builds 40-body Hybrid PhysicsAsset (21 soft-body humanoid + 20 soft joints + 19 unconstrained rigid crystal chunks). */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalResearcher|Authoring")
    static bool PrepareResearcherPhysics(USkeletalMesh* InMesh, bool bApply = true);

    /** Debug/QA helper: trigger live post-death Soft-Body Humanoid + Rigid-Body Crystal Chaos simulation immediately. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalResearcher|Authoring")
    bool TriggerHybridDeathRagdollImmediate();

    // 60fps Dedicated Animation Suite
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Animation") TObjectPtr<UAnimSequence> NeedleVolleyClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Animation") TObjectPtr<UAnimSequence> VeinEruptClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Animation") TObjectPtr<UAnimSequence> ResonancePulseClip;

    // Hovering Needles & Ground Warning VFX Components
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="CrystalResearcher|VFX") TObjectPtr<UStaticMeshComponent> HoverNeedle0;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="CrystalResearcher|VFX") TObjectPtr<UStaticMeshComponent> HoverNeedle1;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="CrystalResearcher|VFX") TObjectPtr<UStaticMeshComponent> HoverNeedle2;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="CrystalResearcher|VFX") TObjectPtr<UDynamicMeshComponent> PulseWarningRing;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> PulseInwardMist;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="CrystalResearcher|VFX") TObjectPtr<UMaterialInterface> PulseWarningRingMaterial;

    // 48kHz Dedicated Crystal Audio Suite
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="CrystalResearcher|Audio") TObjectPtr<USoundBase> NeedleChargeSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="CrystalResearcher|Audio") TObjectPtr<USoundBase> NeedleFireSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="CrystalResearcher|Audio") TObjectPtr<USoundBase> VeinEruptSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="CrystalResearcher|Audio") TObjectPtr<USoundBase> ResonancePulseSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="CrystalResearcher|Audio") TObjectPtr<USoundBase> DeathShatterSound;

    // Combat Tuning — Skill 1: Needle Volley
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0", Units="cm")) float NeedleMinRange = 240.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="400", Units="cm")) float NeedleMaxRange = 1650.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="1.0", Units="s")) float NeedleCooldown = 4.8f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="600", Units="cm/s")) float NeedleSpeed = 1780.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0.3")) float NeedleDamageMultiplier = 0.78f;

    // Combat Tuning — Skill 2: Vein Erupt
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="100", Units="cm")) float VeinMinRange = 260.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="400", Units="cm")) float VeinMaxRange = 1450.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="1.5", Units="s")) float VeinCooldown = 7.2f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0.2", Units="s")) float VeinSlamTime = 0.90f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="80", Units="cm")) float VeinSpikeRadius = 135.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0.5")) float VeinDamageMultiplier = 1.35f;

    // Combat Tuning — Skill 3: Resonance Pulse (Anti-Melee Defense)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="160", Units="cm")) float PulseTriggerRange = 360.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="180", Units="cm")) float PulseRadius = 380.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="2.0", Units="s")) float PulseCooldown = 7.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0.2", Units="s")) float PulseBurstTime = 0.70f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0.5")) float PulseDamageMultiplier = 1.15f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0.0", Units="s")) float PulseSlowSeconds = 5.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="CrystalResearcher|Combat", meta=(ClampMin="0")) int32 PulseBleedStacks = 5;

    // Shared UHumanoidRagdollBudget interface (matches AHundredEyedSlagMonster!)
    int32 SimulatedBodyCount() const;
    bool CanReleaseCorpseBudget() const;
    void FreezeForBudget();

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
    virtual void SetWalkAnimationRate(float Rate) override;
    virtual bool ShouldRunLowSpeedChaseGuard() const override { return false; }
    virtual void ProcessAttackContact(float Previous, float Current) override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
    virtual void StartDeathPresentation() override;

    /** Virtual asset & bone hooks so derived Freshly Corrupted Researcher reuses 100% of combat/AI/ragdoll cleanly. */
    virtual const TCHAR* GetResearcherMeshAssetPath() const;
    virtual const TCHAR* GetResearcherIdleAnimPath() const;
    virtual const TCHAR* GetResearcherWalkAnimPath() const;
    virtual const TCHAR* GetResearcherNeedleAnimPath() const;
    virtual const TCHAR* GetResearcherVeinAnimPath() const;
    virtual const TCHAR* GetResearcherPulseAnimPath() const;
    virtual const TCHAR* GetResearcherHitAnimPath() const;
    virtual const TCHAR* GetResearcherStaggerAnimPath() const;
    virtual const TCHAR* GetResearcherDeathAnimPath() const;
    virtual bool IsBodyRigidCrystalBone(FName BoneName) const { return IsRigidCrystalBone(BoneName); }
    virtual bool HasLeftCrystalHandVFX() const { return true; }

private:
    UStaticMeshComponent* GetHoverNeedle(int32 Index) const;
    FVector ComputeHoverNeedleWorldPos(int32 Index, float ElapsedSec) const;
    void UpdateHoverNeedles(float ElapsedSec);
    void HideAllHoverNeedles();
    void ShowPulseWarningRing(float RadiusCM, float Progress);
    void HidePulseWarningRing();

    void UpdateResearcherLocomotionTransition(float DeltaSeconds);
    float ComputeTransitionBlendSeconds(const UAnimSequence* FromClip, const UAnimSequence* ToClip, bool bToLoop) const;

    bool HasClearSight(const APawn* Victim) const;
    bool CanCastPulse(APawn* Victim) const;
    bool CanCastVeinErupt(APawn* Victim) const;
    bool CanCastNeedleVolley(APawn* Victim) const;
    UAnimSequence* ResolveSkillClip(EResearcherSkillKind Kind) const;

    void FireSingleCrystalNeedle(int32 Index);
    void SpawnVeinEruptCascade();
    void ExecuteResonancePulseBurst();
    void FaceAimPoint(const FVector& WorldPoint, float DeltaSeconds, float TurnRateDeg);
    void PresentDeathShatter();
    void StartHybridDeathRagdoll();
    void CheckFreezeHybridRagdoll();
    void FreezeHybridRagdollPose(bool bFromPhysics);
    void ReleaseHybridRagdollBudget();
    float ComputeTorsoVerticality(float& OutPelvisAboveFloor, float& OutHeadAboveFloor) const;
    static bool IsRigidCrystalBone(FName BoneName);
    static bool IsSoftCoatBone(FName BoneName);

    UFUNCTION() void OnRep_AttackCue();
    UFUNCTION() void OnRep_DeathStart();
    UFUNCTION(NetMulticast, Unreliable) void MulticastResonancePulseFX(FVector_NetQuantize Origin, float RadiusCM);

    UPROPERTY(ReplicatedUsing=OnRep_AttackCue) FResearcherAttackCue AttackCue;
    UPROPERTY(ReplicatedUsing=OnRep_DeathStart) double DeathStartServerTime = -1.0;

    TWeakObjectPtr<APawn> LockedTarget;
    FVector LockedAimLoc = FVector::ZeroVector;
    double NextNeedleAt = 0.0;
    double NextVeinAt = 0.0;
    double NextPulseAt = 0.0;
    uint8 HandledCueSerial = 0;
    EResearcherSkillKind ActiveSkill = EResearcherSkillKind::NeedleVolley;
    bool bChargeAudioPlayed = false;
    bool bNeedleFired[3] = {false, false, false};
    bool bVeinSpawned = false;
    bool bPulseDetonated = false;
    bool bPulseWarningBuilt = false;
    bool bDeathPresented = false;
    FVector PrevLocomotionLoc = FVector::ZeroVector;
    bool bHasPrevLocomotionLoc = false;
    float SmoothedMoveSpeed2D = 0.f;
    float ResearcherLowSpeedSec = 0.f;

    // Post-death Hybrid Ragdoll state (Soft-Body Humanoid + 19 Unconstrained Rigid-Body Crystals)
    FTimerHandle HybridRagdollTimer;
    FMonsterRagdollHandoff HybridHandoff;
    FMonsterMuscleDecayState HybridMuscleDecay;
    UPROPERTY(Transient) FPoseSnapshot FrozenCorpsePose;
    FVector DeathToppleDir = FVector::ZeroVector;
    float DeathFloorZ = 0.f;
    float HybridPhysicsAge = 0.f;
    float HumanoidSettleRamp = 0.f;
    int32 HybridFreezeChecks = 0;
    bool bHasDeathFloorZ = false;
    bool bHybridRagdollSimulating = false;
    bool bHybridRagdollFrozen = false;
    bool bHybridBudgetOwned = false;
};
