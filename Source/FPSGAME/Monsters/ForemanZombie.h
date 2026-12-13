#pragma once

#include "CoreMinimal.h"
#include "MinerZombie.h"
#include "ForemanZombie.generated.h"

class UAnimSequence;
class UCombatStatusFormula;
class UForemanProceduralWhipComponent;
class UForemanWhipAnimInstance;
class UMaterialInterface;
class USkeletalMesh;
class USkeletalMeshComponent;
class USoundBase;

UENUM()
enum class EForemanActionType : uint8
{
    Whip   = 0,
    Howl   = 1,
    Summon = 2
};

USTRUCT()
struct FForemanActionCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() EForemanActionType ActionType = EForemanActionType::Whip;
    UPROPERTY() uint8 VariantIndex = 0;
    UPROPERTY() FVector_NetQuantize StrikeTarget = FVector::ZeroVector;
};

/** Lv8 Lord Mine Foreman Zombie (230 cm hulking pot-bellied brute):
 *  - Continuous 14-bone SK_ForemanWhip braided leather bullwhip driven by real-time World-Space XPBD Soft-Rope
 *    physics (0-twist Bishop skinning, floor coiling, body capsule clearance) during live wielding, handing off
 *    to 14-body / 13-constraint Chaos PhysicsAsset ragdoll on death drop (760-830 cm reach, 2x ATK, +1 Bleed).
 *  - Rallying Warcry Howl (26s CD): horizontal expanding translucent red-white shockwave ring; inspires nearby
 *    friendly monsters + self (+33% speed, +50% ATK for 15s) with continuous expanding red-white foot rings.
 *  - Underground Squad Summon (45s CD): summons 1x ALanternMinerZombie + 2x AMinerZombie (Pickaxe) + 2x AHammerMinerZombie
 *    climbing up out of the earth through billowing black subterranean smoke pits.
 *  - Oversized brass-ribbed Foreman helmet with 1-headshot block/drop passive & dynamic capsule resize (40x118 -> 38x114).
 */
UCLASS(Blueprintable)
class FPSGAME_API AForemanZombie : public AMinerZombie
{
    GENERATED_BODY()
public:
    AForemanZombie(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    bool CanForemanAttackTarget(APawn* Victim) const;
    bool PrepareAttack(APawn* Victim);
    float ForemanStoppingRange() const;
    virtual bool CanMinerAttackTarget(APawn* Victim) const override { return CanForemanAttackTarget(Victim); }
    virtual float MinerCombatStoppingRange() const override { return ForemanStoppingRange(); }

    /** Supplies curated room-level safe floor anchors (e.g. from QuarryCavern special-terrain rooms) as NavMesh-verified summon fallback spots. */
    void SetSafeRoomSummonAnchors(const TArray<FVector>& InWorldAnchors);

    /** Editor authoring: builds 19-body one-way hinge PhysicsAsset on SK_ForemanZombie. */
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Authoring")
    static bool PrepareForemanPhysics(USkeletalMesh* InMesh, bool bApply = true);

    /** Editor authoring: builds 14-body / 13-PhysicsConstraint bullwhip death-drop PhysicsAsset on SK_ForemanWhip. */
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Authoring")
    static bool PrepareWhipPhysics(USkeletalMesh* InWhipMesh, bool bApply = true);

    /** Legacy skeletal whip slot (kept hidden for blueprint serialization compatibility; replaced by ProceduralWhip). */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="ForemanZombie|Equipment")
    TObjectPtr<USkeletalMeshComponent> WhipMesh;

    /** Full-length (760 cm) XPBD soft-rope + Bishop 0-twist procedural braided leather bullwhip. */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="ForemanZombie|Equipment")
    TObjectPtr<UForemanProceduralWhipComponent> ProceduralWhip;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="ForemanZombie|Equipment")
    TObjectPtr<USkeletalMesh> WhipSkeletalAsset;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="ForemanZombie|Visual")
    TObjectPtr<UMaterialInterface> ForemanBodyMaterial;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="ForemanZombie|Visual")
    TObjectPtr<UMaterialInterface> ForemanHeadMaterial;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Animation")
    TObjectPtr<UAnimSequence> HowlClip;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Animation")
    TArray<TObjectPtr<UAnimSequence>> WhipVariants;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Animation")
    TArray<TObjectPtr<UAnimSequence>> HowlVariants;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="ForemanZombie|Audio")
    TObjectPtr<USoundBase> WhipCrackSound;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="ForemanZombie|Audio")
    TObjectPtr<USoundBase> HowlSound;

    // Whip combat tuning (2x extended reach: 760 cm effective + 70 cm grace = 830 cm total)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Combat", meta=(ClampMin="150", Units="cm"))
    float WhipEffectiveReachCM = 760.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Combat", meta=(ClampMin="0", Units="cm"))
    float WhipReachGraceCM = 70.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Combat", meta=(ClampMin="0.5", Units="s"))
    float WhipRecoverySeconds = 1.65f;

    // Rally / Inspire skill tuning
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Rally", meta=(ClampMin="5", Units="s"))
    float HowlCooldownSeconds = 26.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Rally", meta=(ClampMin="300", Units="cm"))
    float HowlTriggerRangeCM = 1650.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Rally", meta=(ClampMin="400", Units="cm"))
    float HowlBuffRadiusCM = 1800.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Rally", meta=(ClampMin="3", Units="s"))
    float InspireDurationSeconds = 15.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Rally", meta=(ClampMin="1.0"))
    float InspireSpeedMultiplier = 1.33f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Rally", meta=(ClampMin="1.0"))
    float InspireAttackMultiplier = 1.5f;

    // Underground Squad Summon skill tuning (every 45s: 1x LanternMiner + 2x Pickaxe Miner + 2x Short-Hammer Miner!)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="10", Units="s"))
    float SummonCooldownSeconds = 45.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="0", ClampMax="4"))
    int32 SummonLanternCount = 1;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="0", ClampMax="8"))
    int32 SummonMinerCount = 2;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="0", ClampMax="8"))
    int32 SummonHammerMinerCount = 2;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="400", Units="cm"))
    float SummonTriggerRangeCM = 2400.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="120", Units="cm"))
    float SummonMinRadiusCM = 185.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="220", Units="cm"))
    float SummonMaxRadiusCM = 460.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="5", ClampMax="30"))
    int32 MaxAliveSummonedMinions = 15;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForemanZombie|Summon", meta=(ClampMin="1.0", Units="s"))
    float SummonEmergeSeconds = 2.38f;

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
    virtual float ApplyMeleeDamage(APawn* Victim) override;

    /** Triggers Rally Inspire buff immediately on authority (used during Howl contact & automated verification). */
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Rally")
    void ExecuteHowlBuff();

    /** Verifies whether Target currently holds active 'inspire' inside UStatusEffectsComponent (for HUD bar audit). */
    UFUNCTION(BlueprintCallable, Category="ForemanZombie|Rally")
    static bool QueryInspireHudStatus(AActor* Target, float& OutRemainingSeconds, FString& OutDisplayName);

private:
    bool CanWhipTarget(APawn* Victim) const;
    bool CanHowlNow(APawn* Victim) const;
    bool CanSummonNow(APawn* Victim) const;
    int32 CountLivingSummons();
    void ExecuteWhipStrike();
    void ExecuteSummonSquad();
    bool FindSummonSpot(const FVector& Origin, const FVector& ForwardDir, float PreferredAngleDeg, float PreferredDistCM,
                        const TArray<FVector>& ExistingSpots, FVector& OutGroundPoint) const;
    void InitializeWhipPhysicsChain();
    void UpdateWhipPresentation(float DeltaSeconds);
    void DropWhipWithPhysics();

    UFUNCTION() void OnRep_ActionCue();
    UFUNCTION(NetMulticast, Unreliable) void MulticastForemanHowl(FVector_NetQuantize GroundOrigin, FVector_NetQuantizeNormal GroundNormal, float MaxRadiusCM);
    UFUNCTION(NetMulticast, Unreliable) void MulticastWhipCrackFX(FVector_NetQuantize ImpactPoint);

    UPROPERTY(ReplicatedUsing=OnRep_ActionCue) FForemanActionCue ActionCue;

    TArray<TWeakObjectPtr<AActor>> SummonedMinions;
    /** Optional authority-only room floor anchors passed by ADungeonRandomEventNode for culvert/chasm/scaffold safety. */
    TArray<FVector> SafeRoomSummonAnchors;
    double NextHowlAt = 0.0;
    double NextSummonAt = 0.0;
    EForemanActionType ActiveActionType = EForemanActionType::Whip;
    bool bSkillEffectApplied = false;
    bool bWhipDropped = false;
    bool bWhipPhysicsReady = false;
    bool bStrikeTargetFinalized = false;
    uint8 HandledActionSerial = 0;
    FVector LockedStrikePoint = FVector::ZeroVector;
    float WhipBlendToPhysics = 1.f;
};
