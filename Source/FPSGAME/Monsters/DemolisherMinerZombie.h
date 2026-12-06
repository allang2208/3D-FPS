#pragma once

#include "CoreMinimal.h"
#include "MinerZombie.h"
#include "DemolisherMinerZombie.generated.h"

class UAnimSequence;
class UAudioComponent;
class UDynamicMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FDemolisherAttackCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() bool bThrowing = false;
    UPROPERTY() uint8 VariantIndex = 0;
};

/**
 * Elite Demolisher Miner Zombie (爆破专家, Lv6 Elite):
 * - Reuses SK_MinerZombie_Base body/skeleton + standard SM_MinerHelmet (1-headshot block & physical drop).
 * - Adds blast-soot body materials + Spine01 chest harness + Hips dynamite satchel/suicide belt + RightHand 3-stick dynamite.
 * - Plan A close-quarters (<240 cm): short-range shove/bash knockback to push players out to bomb distance.
 * - Primary ranged AoE (240..1600 cm): lobs timed 2.0s fuse dynamite bundle (ADemolisherBombProjectile).
 * - Death Self-Destruct: 1.5s kneeling convulsion countdown + 380 cm ground warning ring + HUD screen-edge danger alert ->
 *   hostile-only Meteor-tier detonation (ZERO friendly fire on other monsters) -> ragdoll corpse blast.
 */
UCLASS(Blueprintable)
class FPSGAME_API ADemolisherMinerZombie : public AMinerZombie
{
    GENERATED_BODY()
public:
    ADemolisherMinerZombie(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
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
    virtual bool CanCloseSightToAttack(APawn* Victim) const override { return HasThrowSight(Victim); }

    /** ExplosiveWarningSubsystem query interface for the 1.5s death self-destruct countdown. */
    bool IsSelfDestructCountingDown() const { return State == ENurseState::Dead && DeathDetonateStartServerTime > 0.0 && !bDeathDetonated; }
    float SelfDestructBlastRadius() const { return SelfDestructRadius; }
    float SelfDestructRemaining() const;
    float SelfDestructProgress() const;
    bool SelfDestructExposureTo(APawn* Player, float& OutDistance) const;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Animation") TObjectPtr<UAnimSequence> ShoveClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Animation") TObjectPtr<UAnimSequence> ThrowClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Animation") TObjectPtr<UAnimSequence> DeathDetonateClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Animation") TArray<TObjectPtr<UAnimSequence>> ShoveVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Animation") TArray<TObjectPtr<UAnimSequence>> ThrowVariants;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Visual") TObjectPtr<UMaterialInterface> DemolisherBodyMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Visual") TObjectPtr<UMaterialInterface> DemolisherHeadMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Visual") TObjectPtr<UMaterialInterface> DemolisherHandMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Visual") TObjectPtr<UMaterialInterface> SelfDestructRingMaterial;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Audio") TObjectPtr<USoundBase> ThrowSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Audio") TObjectPtr<USoundBase> ShoveSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Audio") TObjectPtr<USoundBase> ShoveSwingSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Demolisher|Audio") TObjectPtr<USoundBase> FuseCountdownSound;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="100", Units="cm")) float ThrowMinRange = 240.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="300", Units="cm")) float ThrowMaxRange = 1600.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="1", Units="s")) float ThrowCooldown = 6.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="0.1", Units="s")) float ThrowReleaseTime = 0.80f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="0.1", Units="s")) float BombFuseSeconds = 2.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="120", Units="cm")) float BombBlastRadius = 300.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="1")) float BombBlastDamage = 72.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="0", Units="s")) float ShoveRecoveryTime = 0.85f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|Combat", meta=(ClampMin="0", Units="s")) float ThrowRecoveryTime = 0.65f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|SelfDestruct", meta=(ClampMin="0.4", Units="s")) float SelfDestructDelay = 1.50f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|SelfDestruct", meta=(ClampMin="160", Units="cm")) float SelfDestructRadius = 380.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|SelfDestruct", meta=(ClampMin="1")) float SelfDestructDamage = 115.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Demolisher|SelfDestruct", meta=(ClampMin="0", Units="cm/s")) float SelfDestructKnockback = 620.f;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Demolisher|Equipment") TObjectPtr<UStaticMeshComponent> ChestHarnessMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Demolisher|Equipment") TObjectPtr<UStaticMeshComponent> WaistRigMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Demolisher|Equipment") TObjectPtr<UDynamicMeshComponent> SelfDestructWarningRing;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Demolisher|Equipment") TObjectPtr<UPointLightComponent> SelfDestructFlareLight;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Demolisher|Equipment") TObjectPtr<UAudioComponent> SelfDestructFuseAudio;

protected:
    virtual void EnsureAssetsLoaded() override;
    virtual void AlignVisual() override;
    virtual void AttachEquipment() override;
    virtual void ConfigureEquipmentLights() override;
    virtual void UpdateEquipmentVisuals(float DeltaSeconds) override;
    virtual void ReleaseEquipmentOnDeath() override;
    virtual bool ShouldMoveActorForPreRagdollDeathGrounding() const override { return IsSelfDestructCountingDown(); }

    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void ProcessAttackContact(float Previous, float Current) override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
    virtual void StartDeathPresentation() override;

private:
    bool CanShoveTarget(APawn* Victim) const;
    bool CanThrowAt(APawn* Victim) const;
    bool HasThrowSight(const APawn* Victim) const;
    void SetDynamiteInHand(bool bVisible);
    void ReleaseDynamiteProjectile();

    void BeginSelfDestructCountdownVisuals();
    void ExecuteDeathSelfDestruct();
    void PresentDeathDetonation();
    void UnregisterSelfDestructWarning();

    UFUNCTION() void OnRep_AttackCue();
    UFUNCTION() void OnRep_DeathDetonateState();

    UPROPERTY(ReplicatedUsing=OnRep_AttackCue) FDemolisherAttackCue AttackCue;
    UPROPERTY(ReplicatedUsing=OnRep_DeathDetonateState) double DeathDetonateStartServerTime = -1.0;
    UPROPERTY(ReplicatedUsing=OnRep_DeathDetonateState) double DeathDetonateAtServerTime = -1.0;
    UPROPERTY(ReplicatedUsing=OnRep_DeathDetonateState) bool bDeathDetonated = false;

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HandFuseEmberMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WaistFuseEmberMID;

    TWeakObjectPtr<APawn> LockedThrowTarget;
    FVector LockedThrowAimLoc = FVector::ZeroVector;
    double NextThrowAt = 0.0;
    bool bActiveAttackIsThrow = false;
    bool bBombReleased = false;
    bool bSelfDestructWarningRegistered = false;
    bool bSelfDestructCountdownPresented = false;
    bool bSelfDestructBurstPresented = false;
    uint8 HandledCueSerial = 0;
    float FusePulseClock = 0.f;
    float SparkAccum = 0.f;
    float LastWarningRingGroundZ = 0.f;
    FTimerHandle SelfDestructTimer;
};
