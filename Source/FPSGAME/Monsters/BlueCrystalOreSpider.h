#pragma once

#include "CoreMinimal.h"
#include "MinerZombie.h"
#include "BlueCrystalOreSpider.generated.h"

class UAnimSequence;
class UDynamicMeshComponent;
class UMaterialInterface;
class USkeletalMesh;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FOreSpiderAttackCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() bool bIsSlam = false;
    UPROPERTY() double StartServerTime = -1.0;
};

/**
 * Blue Crystal Ore Spider (蓝晶矿石蜘蛛, Lv6 Elite):
 * - QuarryCavern blue-crystal × miner mutation: massive host-rock & sapphire crystal cluster borne by 8 articulated
 *   zombie miner legs/arms, 4 clutching shell arms, 2 overhand throwing arms, and an embedded miner head with recessed
 *   glowing sapphire eyes & fused iron helmet (50-bone semantic non-humanoid skeleton SK_BlueCrystalOreSpider).
 * - Skill 1 — Leap Slam (<= 350 cm, CD 8.0s, 2.00s clip, impact @ 1.10s): ground warning ring -> tiered hostile-only AoE
 *   (Inner <= 200 cm: 2.0x ATK + 2.0s Stun + strong knockback; Outer 200..350 cm: 1.0x ATK + knockback; zero friendly fire).
 * - Skill 2 — Crystal Throw (300..1500 cm, CD 5.5s, 1.50s clip, rip @ 0.38s, release @ 1.12s): rips sapphire shard from
 *   carapace onto CrystalSocket_R and hurls parabolic ABlueCrystalShardProjectile (1.25x ATK, R=220 cm, 65% edge scaling).
 * - Death Sequence: Final Leap Slam (A_OreSpider_DeathSlam 1.55s, impact @ 1.10s dealing full tiered slam damage & stun)
 *   followed immediately by shatter collapse into a grounded blue crystal rubble pile (A_OreSpider_DeathShatter 1.25s).
 *   Zero humanoid ragdoll, zero headlamp/point lights, zero dedicated-server VFX/audio cost.
 */
UCLASS(Blueprintable)
class FPSGAME_API ABlueCrystalOreSpider : public AMinerZombie
{
    GENERATED_BODY()
public:
    ABlueCrystalOreSpider(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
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

    /** Editor authoring: builds 19-body CTF_UseSimpleAsComplex combat hit PhysicsAsset on SK_BlueCrystalOreSpider. */
    UFUNCTION(BlueprintCallable, Category="BlueCrystalOreSpider|Authoring")
    static bool PrepareOreSpiderPhysics(USkeletalMesh* InMesh, bool bApply = true);

    // 60fps Non-Humanoid Animation Suite
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Animation") TObjectPtr<UAnimSequence> ThrowClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Animation") TObjectPtr<UAnimSequence> SlamClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Animation") TObjectPtr<UAnimSequence> DeathSlamClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Animation") TObjectPtr<UAnimSequence> DeathShatterClip;

    // Dedicated Prop & VFX Materials / Audio
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="OreSpider|Equipment") TObjectPtr<UStaticMeshComponent> HeldCrystalMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="OreSpider|VFX") TObjectPtr<UDynamicMeshComponent> SlamWarningRing;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="OreSpider|VFX") TObjectPtr<UMaterialInterface> SlamWarningRingMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="OreSpider|Audio") TObjectPtr<USoundBase> CrystalRipSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="OreSpider|Audio") TObjectPtr<USoundBase> CrystalImpactSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="OreSpider|Audio") TObjectPtr<USoundBase> DeathShatterSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="OreSpider|Audio") TObjectPtr<USoundBase> ThrowSound;

    // Combat Tuning
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="100", Units="cm")) float SlamInnerRadius = 200.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="150", Units="cm")) float SlamOuterRadius = 350.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="0.2", Units="s")) float SlamImpactTime = 1.10f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="1.0", Units="s")) float SlamCooldown = 6.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="0.0", Units="s")) float SlamInnerStunSeconds = 2.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="0.5")) float SlamInnerDamageMultiplier = 2.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="0.5")) float SlamOuterDamageMultiplier = 1.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="100", Units="cm")) float ThrowMinRange = 300.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="400", Units="cm")) float ThrowMaxRange = 1500.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="1.0", Units="s")) float ThrowCooldown = 5.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="0.1", Units="s")) float ThrowRipTime = 0.38f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="0.2", Units="s")) float ThrowReleaseTime = 1.12f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="100", Units="cm")) float ThrowImpactRadius = 220.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Combat", meta=(ClampMin="0.5")) float ThrowDamageMultiplier = 1.25f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Death", meta=(ClampMin="0.3", Units="s")) float DeathSlamImpactTime = 1.10f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="OreSpider|Death", meta=(ClampMin="0.5", Units="s")) float DeathShatterStartTime = 1.55f;

protected:
    virtual void EnsureAssetsLoaded() override;
    virtual void AlignVisual() override;
    virtual void AttachEquipment() override;
    virtual void ConfigureEquipmentLights() override;
    virtual void UpdateEquipmentVisuals(float DeltaSeconds) override;
    virtual void ReleaseEquipmentOnDeath() override;
    virtual bool ShouldMoveActorForPreRagdollDeathGrounding() const override { return false; }
    virtual float GetEmergeSmokePitRadius() const override { return 124.f; }

    virtual float GetAttackDuration() const override;
    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void ProcessAttackContact(float Previous, float Current) override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
    virtual void StartDeathPresentation() override;

private:
    bool CanSlamTarget(APawn* Victim) const;
    bool CanThrowAt(APawn* Victim) const;
    bool HasThrowSight(const APawn* Victim) const;
    void SetHeldCrystalVisible(bool bVisible);
    void ShowSlamWarningRing(float RadiusCM, float Progress, float UrgencyTier);
    void HideSlamWarningRing();
    void ReleaseCrystalShardProjectile();
    void ExecuteTieredSlamDamage(const FVector& SlamOrigin);
    void FaceAimPoint(const FVector& WorldPoint, float DeltaSeconds, float TurnRateDeg);

    void BeginDeathSlamVisuals();
    void ExecuteDeathSlamImpact();
    void PresentDeathSlamImpact();
    void ExecuteDeathShatter();
    void PresentDeathShatter();

    UFUNCTION() void OnRep_AttackCue();
    UFUNCTION() void OnRep_DeathSequenceState();
    UFUNCTION(NetMulticast, Unreliable) void MulticastSlamImpactFX(FVector_NetQuantize SlamOrigin, FVector_NetQuantizeNormal SlamNormal, float RadiusCM);

    UPROPERTY(ReplicatedUsing=OnRep_AttackCue) FOreSpiderAttackCue AttackCue;
    UPROPERTY(ReplicatedUsing=OnRep_DeathSequenceState) double DeathSlamStartServerTime = -1.0;
    UPROPERTY(ReplicatedUsing=OnRep_DeathSequenceState) double DeathSlamHitServerTime = -1.0;
    UPROPERTY(ReplicatedUsing=OnRep_DeathSequenceState) double DeathShatterServerTime = -1.0;
    UPROPERTY(ReplicatedUsing=OnRep_DeathSequenceState) bool bDeathSlamHitDone = false;
    UPROPERTY(ReplicatedUsing=OnRep_DeathSequenceState) bool bDeathShattered = false;

    TWeakObjectPtr<APawn> LockedThrowTarget;
    FVector LockedThrowAimLoc = FVector::ZeroVector;
    FVector LockedSlamDir = FVector::ZeroVector;
    FVector LastWarningRingLoc = FVector::ZeroVector;
    float ActiveSlamLungeAppliedCM = 0.f;
    float ActiveSlamTargetLungeCM = 0.f;
    double NextSlamAt = 0.0;
    double NextThrowAt = 0.0;
    uint8 HandledCueSerial = 0;
    bool bActiveAttackIsSlam = true;
    bool bSlamLungeLocked = false;
    bool bCrystalRipPlayed = false;
    bool bThrowShardReleased = false;
    bool bSlamImpactDone = false;
    bool bSlamWarningBuilt = false;
    bool bDeathSlamPresented = false;
    bool bDeathSlamHitPresented = false;
    bool bDeathShatterPresented = false;
    FTimerHandle DeathSlamImpactTimer;
    FTimerHandle DeathShatterTimer;
};
