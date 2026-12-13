#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MinerZombie.h"
#include "MonsterContextSteering.h"
#include "CrystalCorruptedMiner.generated.h"

class UAnimSequence;
class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USoundBase;
class UStaticMeshComponent;

/** Dual-layer expanding sapphire-silver sonic chant shockwave (Ground Wave + Throat Vocal Wave + 24 Rising Crystalline Motes). */
UCLASS(NotBlueprintable)
class FPSGAME_API ACrystalChantWaveVFX : public AActor
{
    GENERATED_BODY()
public:
    ACrystalChantWaveVFX();

    UFUNCTION(BlueprintCallable, Category = "CrystalCorruptedMiner|VFX")
    void InitializeWave(const FVector& GroundLocation, const FVector& GroundNormal, float MaxRadiusCM = 820.f, float DurationSeconds = 1.15f);

    UFUNCTION(BlueprintCallable, Category = "CrystalCorruptedMiner|VFX")
    void SetPreviewProgress(float Progress01, float MaxRadiusCM = 820.f, FVector CameraWorldLocation = FVector::ZeroVector);

    virtual void Tick(float DeltaSeconds) override;

private:
    struct FChantMote
    {
        float Delay = 0.f;
        float Lifetime = 0.9f;
        float Angle = 0.f;
        float SwirlRate = 0.5f;
        float RadiusFrac = 0.72f;
        float BaseZ = 14.f;
        float RiseHeight = 110.f;
        float SizeStart = 14.f;
        float SizeEnd = 24.f;
        float PeakAlpha = 0.72f;
        float HueMix = 0.5f;
        float TwinkleOffset = 0.f;
        bool bThroatMote = false;
    };

    void EnsureVisualsBuilt();
    void BuildMoteSeeds(uint32 SeedVal);
    void EvaluateVisuals(float CurrentElapsed, const FVector& CameraWorldLocation);
    FVector ResolveActiveCameraLocation() const;

    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> WavePlane;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> VocalPlane;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> CrystalMotes;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WaveMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> VocalMID;

    TArray<FChantMote> Motes;
    TArray<FTransform> MoteTransforms;
    float Elapsed = 0.f;
    float Duration = 1.15f;
    float TotalLifetime = 1.38f;
    float StartRadius = 75.f;
    float EndRadius = 820.f;
    bool bPreviewLocked = false;
};

UENUM()
enum class ECrystalMinerActionType : uint8
{
    BasicSwing     = 0,
    CrystalChant   = 1,
    CrystalBurst   = 2,
    FrenziedCharge = 3
};

USTRUCT()
struct FCrystalMinerActionCue
{
    GENERATED_BODY()
    UPROPERTY() uint8 Serial = 0;
    UPROPERTY() ECrystalMinerActionType ActionType = ECrystalMinerActionType::BasicSwing;
    UPROPERTY() uint8 VariantIndex = 0;
};

/**
 * Lv7 Boss — 「晶体侵蚀的矿工」 (Crystal-Corrupted Pickaxe Miner Boss, spawned by Red High-Risk Mine Event #13).
 *
 * Visual: Built on 55-bone SK_MinerZombie_Base_Skeleton with faceted sapphire magic crystal clusters erupting
 *         from both eye sockets, lateral neck seams, and upper/mid back geode ridge (zero dynamic lights).
 * Combat Kit:
 *   - Basic Attack   : Pickaxe swing (reuses A_MinerZombie_Attack variants), Physical Damage.
 *   - Special 1 吟唱 : Expanding sapphire-cyan concentric ring AoE (ACrystalChantWaveVFX, M_CrystalChantWave),
 *                      Magic Damage + reduces target SAN via UFPSSurvivalComponent::ApplySanityDamage.
 *   - Special 2 魔晶爆发: Retargeted BlueCrystalResearcher ResonancePulse animation + ABlueCrystalPulseBurstVFX,
 *                      AoE Magic Damage + 5s 40% Slow + 5-stack Bleeding.
 *   - Special 3 狂暴挥击: Charges aggressively toward target while repeatedly swinging pickaxe across 4 multi-hit
 *                      Physical cleave windows (Colab HY-Motion A_CrystalMiner_FrenziedCharge).
 */
UCLASS(Blueprintable)
class FPSGAME_API ACrystalCorruptedMiner : public AMinerZombie
{
    GENERATED_BODY()
public:
    ACrystalCorruptedMiner(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    bool CanCrystalMinerAttackTarget(APawn* Victim) const;
    bool PrepareAttack(APawn* Victim);
    float CrystalMinerStoppingRange() const;
    virtual bool CanMinerAttackTarget(APawn* Victim) const override { return CanCrystalMinerAttackTarget(Victim); }
    virtual float MinerCombatStoppingRange() const override { return CrystalMinerStoppingRange(); }
    virtual void OnHelmetDetachedStateChanged(bool bDetached) override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;

    /** Headless D3D12 visual QA helper: spawns an instant frozen dual-layer blue-white chant wave + motes at exact progress. */
    UFUNCTION(BlueprintCallable, Category = "CrystalCorruptedMiner|QA")
    ACrystalChantWaveVFX* SpawnChantWavePreviewForQA(float Progress01 = 0.42f, float RadiusCM = 820.f, FVector CameraWorldLocation = FVector::ZeroVector);

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Animation")
    TObjectPtr<UAnimSequence> ChantClip;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Animation")
    TObjectPtr<UAnimSequence> CrystalBurstClip;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Animation")
    TObjectPtr<UAnimSequence> FrenziedChargeClip;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "CrystalCorruptedMiner|Audio")
    TObjectPtr<USoundBase> ChantSound;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "CrystalCorruptedMiner|Audio")
    TObjectPtr<USoundBase> CrystalBurstSound;

    // Special 1: 吟唱 (Blue Expanding Ring AoE -> Magic Damage + SAN Drain)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Chant", meta = (ClampMin = "4", Units = "s"))
    float ChantCooldownSeconds = 13.5f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Chant", meta = (ClampMin = "200", Units = "cm"))
    float ChantRadiusCM = 820.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Chant", meta = (ClampMin = "0.2"))
    float ChantDamageMultiplier = 1.15f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Chant", meta = (ClampMin = "1.0"))
    float ChantSanityLoss = 14.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|Chant", meta = (ClampMin = "0.1", Units = "s"))
    float ChantTriggerTime = 0.58f;

    // Special 2: 魔晶爆发 (Researcher ResonancePulse Animation + VFX -> AoE Magic Damage + Slow + Bleed)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|CrystalBurst", meta = (ClampMin = "5", Units = "s"))
    float BurstCooldownSeconds = 16.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|CrystalBurst", meta = (ClampMin = "180", Units = "cm"))
    float BurstRadiusCM = 420.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|CrystalBurst", meta = (ClampMin = "0.3"))
    float BurstDamageMultiplier = 1.45f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|CrystalBurst", meta = (ClampMin = "0.1", Units = "s"))
    float BurstTriggerTime = 0.70f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|CrystalBurst", meta = (ClampMin = "1.0", Units = "s"))
    float BurstSlowSeconds = 5.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|CrystalBurst", meta = (ClampMin = "1"))
    int32 BurstBleedStacks = 5;

    // Special 3: 狂暴挥击 (Charging Multi-Hit Pickaxe Slash Rush — Colab HY-Motion)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|FrenziedCharge", meta = (ClampMin = "6", Units = "s"))
    float FrenzyCooldownSeconds = 18.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|FrenziedCharge", meta = (ClampMin = "160", Units = "cm"))
    float FrenzyMinTriggerRangeCM = 240.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|FrenziedCharge", meta = (ClampMin = "400", Units = "cm"))
    float FrenzyMaxTriggerRangeCM = 1050.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|FrenziedCharge", meta = (ClampMin = "150", Units = "cm/s"))
    float FrenzyChargeSpeedCM = 245.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|FrenziedCharge", meta = (ClampMin = "120", Units = "cm"))
    float FrenzyCleaveRadiusCM = 245.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalCorruptedMiner|FrenziedCharge", meta = (ClampMin = "0.2"))
    float FrenzyHitDamageMultiplier = 0.78f;

protected:
    virtual void EnsureAssetsLoaded() override;
    virtual void AlignVisual() override;
    virtual void AttachEquipment() override;
    virtual void ConfigureEquipmentLights() override;
    virtual void UpdateEquipmentVisuals(float DeltaSeconds) override;
    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void ProcessAttackContact(float Previous, float Current) override;
    virtual void ReleaseEquipmentOnDeath() override;

private:
    bool CanCastChant(APawn* Victim) const;
    bool CanCastCrystalBurst(APawn* Victim) const;
    bool CanCastFrenziedCharge(APawn* Victim) const;
    bool CanBasicPickaxeSwing(APawn* Victim) const;

    void ExecuteCrystalChantAuthority();
    void ExecuteCrystalBurstAuthority();
    void ExecuteFrenzyCleaveHitAuthority(int32 StrikeIndex, bool bFinalStrike);
    void ShowBurstWarningRing(float RadiusCM, float Progress01);
    void HideBurstWarningRing();
    void ShowChantTelegraphRing(float Progress01);
    void HideChantTelegraphRing();
    void TraceGroundUnderFeet(FVector& OutGroundPos, FVector& OutGroundNormal) const;

    UFUNCTION() void OnRep_ActionCue();
    UFUNCTION(NetMulticast, Unreliable) void MulticastCrystalChantFX(FVector_NetQuantize GroundOrigin, FVector_NetQuantizeNormal GroundNormal, float RadiusCM);
    UFUNCTION(NetMulticast, Unreliable) void MulticastCrystalBurstFX(FVector_NetQuantize GroundOrigin, float RadiusCM);
    UFUNCTION(NetMulticast, Unreliable) void MulticastFrenzySwingFX(uint8 StrikeIndex);

    UPROPERTY(VisibleAnywhere, Category = "CrystalCorruptedMiner|VFX")
    TObjectPtr<UDynamicMeshComponent> BurstWarningRing;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> BurstWarningMID;

    UPROPERTY(VisibleAnywhere, Category = "CrystalCorruptedMiner|VFX")
    TObjectPtr<UStaticMeshComponent> ChantTelegraphRing;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> ChantTelegraphMID;

    UPROPERTY(ReplicatedUsing = OnRep_ActionCue)
    FCrystalMinerActionCue ActionCue;

    ECrystalMinerActionType ActiveActionType = ECrystalMinerActionType::BasicSwing;
    uint8 HandledActionSerial = 0;
    double NextChantAt = 0.0;
    double NextBurstAt = 0.0;
    double NextFrenzyAt = 0.0;
    bool bSkillEffectApplied = false;
    bool bBurstWarningBuilt = false;
    uint8 FrenzyHitsTriggeredMask = 0;
    float ActiveClipDuration = 1.25f;
    FMonsterSteerMemory FrenzySteerMemory;
    bool bFrenzySpeedOverrideActive = false;
    bool bRecoveryIdleBlended = false;
};
