#pragma once

#include "CoreMinimal.h"
#include "MinerZombie.h"
#include "HammerMinerZombie.generated.h"

class UAnimSequence;
class USoundBase;

USTRUCT()
struct FHammerMinerSwingCue
{
    GENERATED_BODY()

    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() uint8 VariantIndex = 0;
    UPROPERTY() bool bHeavy = false;
};

/**
 * Normal-rank Mine Short-Hammer Zombie (矿工（短锤）):
 * - Reuses SK_MinerZombie_Base body/skeleton, standard SM_MinerHelmet (1-headshot block & physical drop),
 *   and shared idle/walk/hit/stagger/death/emerge locomotion.
 * - Wields a bespoke 46 cm forged octagonal mine single-jack short hammer (SM_MinerShortHammer) with
 *   3 tailored 60fps attacks: snappy vertical overhead smash, diagonal forehand hook, and telegraphed 3rd-hit heavy slam.
 * - Close-quarters flanking brawler: shorter reach (158*1.5 = 237 cm + 22 grace), faster movement (255 cm/s),
 *   wider flanking arc (0.42), short windup step-lunge, 3-hit light-light-heavy cadence, and +10% bare-skull frenzy on helmet loss.
 */
UCLASS(Blueprintable)
class FPSGAME_API AHammerMinerZombie : public AMinerZombie
{
    GENERATED_BODY()
public:
    AHammerMinerZombie(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);
    virtual void BeginPlay() override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void OnHelmetDetachedStateChanged(bool bDetached) override;
    virtual float MinerCombatStoppingRange() const override;

    /** Authority-side attack selector called by UMonsterCombatComponent::TryAttack before entering Attack state. */
    bool PrepareAttack(APawn* Victim);

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Animation") TArray<TObjectPtr<UAnimSequence>> LightAttackVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Animation") TObjectPtr<UAnimSequence> HeavyAttackClip;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Combat", meta=(ClampMin="1.0", ClampMax="2.5")) float HeavySwingDamageMultiplier = 1.35f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Combat", meta=(ClampMin="1.0", ClampMax="1.5")) float HelmetLostSpeedMultiplier = 1.10f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Combat", meta=(ClampMin="1", ClampMax="6")) int32 HeavyComboStride = 3;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Combat", meta=(ClampMin="1.0", Units="s")) float ComboResetSeconds = 4.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float LightContactTime = 0.44f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float LightContactEnd = 0.58f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float LightSwingSoundTime = 0.32f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float LightRecoveryTime = 0.62f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float HeavyContactTime = 0.54f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float HeavyContactEnd = 0.70f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float HeavySwingSoundTime = 0.40f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Timing", meta=(ClampMin="0", Units="s")) float HeavyRecoveryTime = 0.95f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Knockback", meta=(ClampMin="0", Units="cm/s")) float LightKnockbackSpeed = 320.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Knockback", meta=(ClampMin="0", Units="cm/s")) float LightKnockbackLift = 85.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Knockback", meta=(ClampMin="0", Units="cm/s")) float HeavyKnockbackSpeed = 560.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Knockback", meta=(ClampMin="0", Units="cm/s")) float HeavyKnockbackLift = 145.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Lunge", meta=(ClampMin="0", Units="cm")) float LightLungeDistanceCM = 28.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Lunge", meta=(ClampMin="0", Units="cm")) float HeavyLungeDistanceCM = 36.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Lunge", meta=(ClampMin="0", Units="s")) float StrikeLungeStartTime = 0.16f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="HammerMiner|Lunge", meta=(ClampMin="0", Units="s")) float StrikeLungeEndTime = 0.36f;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="HammerMiner|State") bool bCurrentSwingHeavy = false;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="HammerMiner|State") int32 ConsecutiveSwingCount = 0;

protected:
    virtual void EnsureAssetsLoaded() override;
    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;

    UFUNCTION() void OnRep_SwingCue();
    void ApplySwingProfile(bool bHeavy, uint8 VariantIndex);

    UPROPERTY(ReplicatedUsing=OnRep_SwingCue) FHammerMinerSwingCue SwingCue;
    uint8 HandledSwingSerial = 0;
    uint8 LastLightVariantIndex = 255;
    float BaseWalkSpeed = 255.f;
    float BaseAttackDamage = 14.f;
    bool bBaseStatsCaptured = false;
    bool bHelmetLostFrenzyApplied = false;
    double LastAttackStartWorldTime = -100.0;
    float ActiveLungeAppliedCM = 0.f;
    float ActiveSwingPitchMin = 1.06f;
    float ActiveSwingPitchMax = 1.14f;
    float ActiveSwingVolume = 0.96f;
};
