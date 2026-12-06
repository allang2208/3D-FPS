#pragma once

#include "CoreMinimal.h"
#include "MinerZombie.h"
#include "LanternMinerZombie.generated.h"

class UAnimSequence;
class UMaterialInterface;
class UPointLightComponent;
class USoundBase;
class UStaticMeshComponent;

USTRUCT()
struct FLanternMinerAttackCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() bool bThrowing = false;
    UPROPERTY() uint8 VariantIndex = 0;
};

/** Elite Lantern Miner Zombie sharing Base Body A: coal-soot variant, rock hammer slam, spinning kerosene lantern throw + fire burn zone. */
UCLASS(Blueprintable)
class FPSGAME_API ALanternMinerZombie : public AMinerZombie
{
    GENERATED_BODY()
public:
    ALanternMinerZombie(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    bool CanAttackTarget(APawn* Victim) const;
    bool PrepareAttack(APawn* Victim);
    float CombatStoppingRange() const;
    virtual bool CanMinerAttackTarget(APawn* Victim) const override { return CanAttackTarget(Victim); }
    virtual float MinerCombatStoppingRange() const override { return CombatStoppingRange(); }
    virtual bool CanCloseSightToAttack(APawn* Victim) const override { return HasThrowSight(Victim); }

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Animation") TObjectPtr<UAnimSequence> SlamClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Animation") TObjectPtr<UAnimSequence> ThrowClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Animation") TArray<TObjectPtr<UAnimSequence>> SlamVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Animation") TArray<TObjectPtr<UAnimSequence>> ThrowVariants;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="LanternMiner|Audio") TObjectPtr<USoundBase> SlamSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="LanternMiner|Audio") TObjectPtr<USoundBase> ThrowSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="LanternMiner|Visual") TObjectPtr<UMaterialInterface> LanternBodyMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="LanternMiner|Visual") TObjectPtr<UMaterialInterface> LanternHeadMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="LanternMiner|Visual") TObjectPtr<UMaterialInterface> LanternHandMaterial;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="0")) float MagicAttack = 21.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="100", Units="cm")) float ThrowMinRange = 280.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="200", Units="cm")) float ThrowMaxRange = 1600.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="1", Units="s")) float ThrowCooldown = 4.8f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="0", Units="s")) float ThrowReleaseTime = 0.58f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="60", Units="cm")) float BurnZoneRadius = 230.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="1", Units="s")) float BurnZoneDuration = 4.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="0", Units="s")) float MeleeRecoveryTime = 1.05f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="LanternMiner|Combat", meta=(ClampMin="0", Units="s")) float ThrowRecoveryTime = 0.65f;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="LanternMiner|Equipment") TObjectPtr<UStaticMeshComponent> HandLanternMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="LanternMiner|Equipment") TObjectPtr<UPointLightComponent> HandLanternLight;

protected:
    virtual void EnsureAssetsLoaded() override;
    virtual void AlignVisual() override;
    virtual void AttachEquipment() override;
    virtual void ConfigureEquipmentLights() override;
    virtual void UpdateEquipmentVisuals(float DeltaSeconds) override;
    virtual void ReleaseEquipmentOnDeath() override;

    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void ProcessAttackContact(float Previous, float Current) override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
    virtual void StartDeathPresentation() override;

private:
    bool CanMeleeTarget(APawn* Victim) const;
    bool CanThrowAt(APawn* Victim) const;
    bool HasThrowSight(const APawn* Victim) const;
    void SetLanternInHand(bool bVisible);
    FQuat ComputeThrowLanternRotation(float ElapsedSeconds) const;
    void ReleaseLanternProjectile();

    UFUNCTION() void OnRep_AttackCue();
    UPROPERTY(ReplicatedUsing=OnRep_AttackCue) FLanternMinerAttackCue AttackCue;

    TWeakObjectPtr<APawn> LockedThrowTarget;
    double NextThrowAt = 0.0;
    bool bActiveAttackIsThrow = false;
    bool bLanternReleased = false;
    bool bHandLanternDropped = false;
    uint8 HandledCueSerial = 0;
    float FlickerClock = 0.f;
    float ThrowVisualElapsed = 0.f;
    FTransform HandLanternRestRelativeTransform = FTransform::Identity;
};
