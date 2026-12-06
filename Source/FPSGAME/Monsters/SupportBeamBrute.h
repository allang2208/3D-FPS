#pragma once

#include "CoreMinimal.h"
#include "MinerZombie.h"
#include "SupportBeamBrute.generated.h"

class UAnimSequence;
class UDecalComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraSystem;
class USkeletalMesh;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ESupportBeamPhase : uint8
{
    Armed    = 0,
    Breaking = 1,
    Unarmed  = 2
};

UENUM(BlueprintType)
enum class ESupportBeamChargeState : uint8
{
    None    = 0,
    Windup  = 1,
    Rush    = 2,
    Recover = 3
};

/** Lightweight client-only 3D tumbling debris burst (sculpted oak splinters + wood dust on guard/break; sculpted mine-slate rock chunks + dust on charge steps). */
UCLASS(NotBlueprintable)
class FPSGAME_API ASupportBeamDebrisBurst : public AActor
{
    GENERATED_BODY()
public:
    ASupportBeamDebrisBurst();
    void LaunchBurst(const FVector& Origin, const FVector& NormalDir, UMaterialInterface* InMat, int32 Count, float SpeedMin, float SpeedMax, float ShardScaleCm, float LifeSeconds, bool bIsStone = false, float KnownFloorWorldZ = -1e9f);
    virtual void Tick(float DeltaSeconds) override;

private:
    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Shards;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> DustPuffs;
    struct FShardState
    {
        FVector Pos;
        FVector Vel;
        FRotator Rot;
        FRotator AngVel;
        FVector Scale;
        bool bBounced = false;
    };
    struct FPuffState
    {
        FVector StartOffset;
        FVector Dir;
        float Speed = 110.f;
        float RiseSpeed = 55.f;
        float SizeStart = 28.f;
        float SizeEnd = 82.f;
        float Life = 0.58f;
        float Roll0 = 0.f;
        float RollVel = 32.f;
    };
    TArray<FShardState> States;
    TArray<FPuffState> Puffs;
    float FloorLocalZ = -90.f;
    float Elapsed = 0.f;
    float Duration = 1.2f;
};

/** Multi-layer client-only Phase-2 Ground-Slam VFX:
 *  - Radiating shattered stone crater decal (M_SupportBeam_SlamCrack, fades smoothly over 3.5s)
 *  - Expanding kinetic ground shockwave dust ring (M_SupportBeam_SlamWave, 28 -> 225 cm in 0.42s)
 *  - 28 angular dark mine-slate rock chunks (SM_SupportBeam_RockChunk) with true 1-bounce floor physics
 *  - 18 camera-facing volumetric billowing mine-dust plumes (M_SupportBeam_SlamDust + DepthFade + per-instance alpha)
 */
UCLASS(NotBlueprintable)
class FPSGAME_API ASupportBeamSlamVFX : public AActor
{
    GENERATED_BODY()
public:
    ASupportBeamSlamVFX();
    UFUNCTION(BlueprintCallable, Category="SupportBeamBrute|VFX")
    void LaunchSlam(const FVector& Origin, const FVector& SurfaceNormal, float RadiusCM = 165.f, const FVector& OverrideCameraLoc = FVector::ZeroVector);

    UFUNCTION(BlueprintCallable, Category="SupportBeamBrute|VFX")
    void EvaluateAtAgeForAudit(float AgeSeconds, const FVector& CameraLoc);

    virtual void Tick(float DeltaSeconds) override;

private:
    void UpdateVisuals(float AgeSeconds, const FVector& ViewLoc);

    UPROPERTY() TObjectPtr<USceneComponent> Root;
    UPROPERTY() TObjectPtr<UDecalComponent> CrackDecal;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> ShockwaveRing;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> RockChunks;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> DustPlumes;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrackMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WaveMID;

    struct FRockState
    {
        FVector StartOffset;
        FVector Vel0;
        FRotator Rot0;
        FRotator AngVel;
        FVector Scale;
        float GroundLocalZ = 3.f;
    };
    struct FDustState
    {
        FVector StartOffset;
        FVector Dir;
        float Speed = 180.f;
        float RiseSpeed = 95.f;
        float SizeStart = 60.f;
        float SizeEnd = 165.f;
        float Life = 1.15f;
        float Delay = 0.f;
        float Roll0 = 0.f;
        float RollVel = 24.f;
    };
    TArray<FRockState> Rocks;
    TArray<FDustState> Dusts;
    FVector ImpactNormal = FVector::UpVector;
    FVector CachedAuditCamera = FVector::ZeroVector;
    float BlastRadiusCM = 165.f;
    float Elapsed = 0.f;
    bool bLaunched = false;
};

/** Lv6 Elite Mine Support-Beam Brute (218 cm hulking miner zombie with dual-phase timber-beam combat):
 *  - Phase 1 (Armed): carries a 168 cm iron-banded mine timber beam in both hands (live 2-hand palm-locked).
 *    Frontal +/-75 deg physical/ranged hits are absorbed 65% by BeamDurability (420) with flying wood splinters
 *    and dense timber guard SFX; magic, fire, elemental, status DoTs, and flank/rear hits bypass the shield!
 *    Armed attack: BeamThrust horizontal battering-ram lunge (1.45x ATK, 325 cm reach, 520 cm/s knockback, 3.4s CD).
 *  - Phase Transition (BeamBreak, 2.60 s): once BeamDurability reaches 0 (or Health <= 50% MaxHealth), interrupts armed
 *    attacks, slams & snaps the timber over his raised right knee into two splintered halves (SM_SupportBeam_HalfL/R)
 *    at t=0.62s with wood-snap burst, then coils & whip-flings both halves outward as tumbling Chaos rigid bodies at t=1.54s.
 *  - Phase 2 (Enraged Unarmed): permanent +50% move speed boost (165 -> 247.5 cm/s) and +25% attack power boost
 *    (52 -> 65 base ATK; UnarmedSlam 94 dmg, UnarmedCharge 104 dmg), blazing crimson red eye glow, no frontal shield.
 *  - Dual-Phase Bull-Rush Charge: Armed battering-ram charge (560 cm/s, 83 dmg) & Unarmed enraged shoulder-check
 *    charge (840 cm/s [+50%], 104 dmg [+25%]) with windup telegraph, swept capsule dash, knockback + stun, & crash VFX.
 *  - Mine-family crushed lampless steel helmet passive (1 headshot block + physical knock-off; strictly NO headlamp).
 */
UCLASS(Blueprintable)
class FPSGAME_API ASupportBeamBrute : public AMinerZombie
{
    GENERATED_BODY()
public:
    ASupportBeamBrute(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void MoveBlockedBy(const FHitResult& Impact) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    bool IsBeamBreaking() const { return BeamPhase == ESupportBeamPhase::Breaking && State != ENurseState::Dead; }
    bool IsBeamIntact() const { return BeamPhase == ESupportBeamPhase::Armed; }
    bool IsCharging() const { return ChargeState != ESupportBeamChargeState::None && State != ENurseState::Dead; }
    float EffectiveAttackPower() const { return BaseAttackPower * (BeamPhase == ESupportBeamPhase::Unarmed ? EnragedAttackPowerMultiplier : 1.f); }
    float EffectiveChargeSpeedCM() const { return ArmedChargeSpeedCM * (BeamPhase == ESupportBeamPhase::Unarmed ? EnragedMoveSpeedMultiplier : 1.f); }
    bool CanStartCharge(APawn* Victim) const;
    bool ShouldStartCharge(APawn* Victim) const;
    bool StartCharge(APawn* Victim);
    bool PrepareAttack(APawn* Victim);
    virtual bool CanMinerAttackTarget(APawn* Victim) const override;
    virtual float MinerCombatStoppingRange() const override;

    /** Editor authoring: builds 19-body one-way hinge PhysicsAsset on SK_SupportBeamBrute. */
    UFUNCTION(BlueprintCallable, Category="SupportBeamBrute|Authoring")
    static bool PrepareBrutePhysics(USkeletalMesh* InMesh, bool bApply = true);

    // Modular watertight props (PrimaryWeaponMesh holds SM_SupportBeam_Intact; MinerHelmet holds lampless crushed helmet)
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="SupportBeamBrute|Equipment")
    TObjectPtr<UStaticMeshComponent> BrokenBeamLeftMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="SupportBeamBrute|Equipment")
    TObjectPtr<UStaticMeshComponent> BrokenBeamRightMesh;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Visual")
    TObjectPtr<UMaterialInterface> BruteBodyMaterial;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Visual")
    TObjectPtr<UMaterialInterface> SplinterWoodMaterial;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Visual")
    TObjectPtr<UMaterialInterface> TimberWoodMaterial;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Visual")
    TObjectPtr<UMaterialInterface> MineRockMaterial;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|VFX")
    TObjectPtr<UNiagaraSystem> SlamConcreteNiagara;

    // Dual-phase 60fps animation set
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> ArmedIdleClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> ArmedWalkClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> BeamThrustClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> BeamSweepClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> ArmedChargeClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> BeamBreakClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> ArmedHitClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> ArmedStaggerClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> UnarmedIdleClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> UnarmedWalkClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> UnarmedSlamClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> UnarmedChargeClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> UnarmedHitClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Animation") TObjectPtr<UAnimSequence> UnarmedStaggerClip;

    // Dedicated combat SFX (Audio V3: real studio Foley layered masters + 4-step random SoundCue)
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> BeamGuardHitSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> BeamBreakSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> BeamThrustSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> BeamSweepSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> FistSlamSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> ChargeRoarSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> ChargeAoeImpactSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> HeavyStepCue;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="SupportBeamBrute|Audio") TObjectPtr<USoundBase> BruteDeathSound;

    // Replicated dual-phase combat state
    UPROPERTY(ReplicatedUsing=OnRep_BeamPhase, VisibleAnywhere, BlueprintReadOnly, Category="SupportBeamBrute|Phase")
    ESupportBeamPhase BeamPhase = ESupportBeamPhase::Armed;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Phase", meta=(ClampMin="50"))
    float MaxBeamDurability = 840.f;

    UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category="SupportBeamBrute|Phase")
    float BeamDurability = 840.f;

    UPROPERTY(Replicated)
    float BeamBreakStartServerTime = 0.f;

    // Replicated dual-phase bull-rush charge state
    UPROPERTY(ReplicatedUsing=OnRep_ChargeState, VisibleAnywhere, BlueprintReadOnly, Category="SupportBeamBrute|Charge")
    ESupportBeamChargeState ChargeState = ESupportBeamChargeState::None;

    UPROPERTY(Replicated)
    float ChargeStateStartServerTime = 0.f;

    UPROPERTY(Replicated)
    uint8 bChargeUsesBeam = 1;

    // Replicated Phase-1 attack variant (0 = Massive Forward Push BeamThrust, 1 = Wide 145-deg Horizontal BeamSweep)
    UPROPERTY(Replicated)
    uint8 ActiveArmedAttackStyle = 0;

    UPROPERTY(ReplicatedUsing=OnRep_ArmedAttackSerial)
    uint8 ArmedAttackSerial = 0;

    // Phase 1 / Phase 2 tuning parameters (Beam break grants exact +50% move speed & +25% attack power!)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="10", ClampMax="120"))
    float BeamShieldHalfAngleDeg = 75.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="0", ClampMax="0.95"))
    float BeamShieldReductionRatio = 0.50f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="50", Units="cm/s"))
    float ArmedWalkSpeedCM = 165.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="1.0", ClampMax="3.0"))
    float EnragedMoveSpeedMultiplier = 1.50f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="50", Units="cm/s"))
    float UnarmedWalkSpeedCM = 247.5f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="10"))
    float BaseAttackPower = 52.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="1.0", ClampMax="3.0"))
    float EnragedAttackPowerMultiplier = 1.25f;

    // Bull-Rush Charge tuning (Armed battering-ram & Enraged Unarmed shoulder-check)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="200", Units="cm/s"))
    float ArmedChargeSpeedCM = 560.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="180", Units="cm"))
    float ChargeMinRangeCM = 295.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="400", Units="cm"))
    float ArmedChargeMaxRangeCM = 1050.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="400", Units="cm"))
    float UnarmedChargeMaxRangeCM = 1220.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="300", Units="cm"))
    float ArmedChargeDistanceCM = 920.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="300", Units="cm"))
    float UnarmedChargeDistanceCM = 1150.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.1", Units="s"))
    float ChargeWindupSeconds = 0.50f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.1", Units="s"))
    float ChargeRushLoopStartSeconds = 0.50f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.2", Units="s"))
    float ArmedChargeRushLoopDurationSeconds = 1.20f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.2", Units="s"))
    float ChargeRushLoopDurationSeconds = 1.00f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.2", Units="s"))
    float ArmedChargeRecoverSeconds = 0.70f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.2", Units="s"))
    float UnarmedChargeRecoverSeconds = 0.65f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="1.0", Units="s"))
    float ArmedChargeCooldownSeconds = 6.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="1.0", Units="s"))
    float UnarmedChargeCooldownSeconds = 4.5f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.5", ClampMax="4.0"))
    float ChargeDamageMultiplier = 1.60f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="100", Units="cm"))
    float ChargeAoeRadiusCM = 500.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Charge", meta=(ClampMin="0.0", Units="s"))
    float ChargeStunSeconds = 1.5f;

    // Crimson Red Eye Emissive Glow intensities (ACES-calibrated pure blood-red: Phase 1 -> Phase 2 Enraged -> Charge Surge)
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Visual", meta=(ClampMin="0.0"))
    float EyeGlowArmedIntensity = 5.5f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Visual", meta=(ClampMin="0.0"))
    float EyeGlowEnragedIntensity = 10.5f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Visual", meta=(ClampMin="0.0"))
    float EyeGlowChargeIntensity = 15.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="120", Units="cm"))
    float BeamThrustReachCM = 280.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="120", Units="cm"))
    float BeamSweepReachCM = 268.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="100", Units="cm"))
    float UnarmedSlamReachCM = 225.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="0.5", ClampMax="2.5"))
    float ArmedAttackPlayRate = 1.50f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Combat", meta=(ClampMin="60", Units="cm"))
    float UnarmedSlamArcRadiusCM = 165.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Phase", meta=(ClampMin="0.1", ClampMax="0.9"))
    float BeamBreakHealthThresholdRatio = 0.50f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Phase", meta=(ClampMin="1.0", Units="s"))
    float BeamBreakDurationSeconds = 2.60f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Phase", meta=(ClampMin="0.1", Units="s"))
    float BeamSnapTimeSeconds = 0.62f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="SupportBeamBrute|Phase", meta=(ClampMin="0.4", Units="s"))
    float BeamFlingTimeSeconds = 1.54f;

protected:
    virtual void EnsureAssetsLoaded() override;
    virtual void AlignVisual() override;
    virtual void AttachEquipment() override;
    virtual void ConfigureEquipmentLights() override;
    virtual void UpdateEquipmentVisuals(float DeltaSeconds) override;
    virtual void ReleaseEquipmentOnDeath() override;
    virtual bool ShouldMoveActorForPreRagdollDeathGrounding() const override { return true; }
    virtual bool ShouldRunLowSpeedChaseGuard() const override { return !IsBeamBreaking() && !IsCharging(); }

    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
    virtual void SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining) override;
    virtual float GetAttackDuration() const override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void ProcessAttackContact(float Previous, float Current) override;

private:
    float ActiveAttackPlayRate() const;
    void ApplyPhaseProfile(ESupportBeamPhase Phase);
    void BeginBeamBreakTransition();
    void SwapBeamToBrokenHalves(bool bPlayFX);
    void FlingBrokenHalvesWithPhysics();
    void FlingSingleHalf(UStaticMeshComponent* HalfMesh, FName HandBone, float OutwardSign);
    void EnterPhase2Unarmed();
    void ExecutePhase1BeamSweep();
    void ExecutePhase2FistSlam();
    void UpdateTwoHandBeamTransform();
    void UpdateEyeGlow(float DeltaSeconds);
    void SpawnDebrisBurst(const FVector& Origin, const FVector& NormalDir, bool bStone, int32 Count, float SpeedMin, float SpeedMax, float ScaleCm);

    // Bull-Rush Charge implementation
    UAnimSequence* ActiveChargeClip() const;
    bool BuildChargeDirection(const APawn* Victim, FVector& OutDirection) const;
    void SetChargeState(ESupportBeamChargeState Next);
    void BeginChargeRush();
    void StopChargeMotion();
    void CancelCharge();
    void TickCharge(float DeltaSeconds);
    void TryConsumeChargeSweepImpact();
    void ApplyChargeImpactToVictim(AActor* Victim, const FVector& ImpactPoint, const FVector& ImpactDir);

    UFUNCTION() void OnRep_BeamPhase();
    UFUNCTION() void OnRep_ChargeState();
    UFUNCTION() void OnRep_ArmedAttackSerial();
    UFUNCTION(NetMulticast, Unreliable) void MulticastBeamGuardImpact(FVector_NetQuantize ImpactPoint, FVector_NetQuantizeNormal ImpactNormal);
    UFUNCTION(NetMulticast, Unreliable) void MulticastBeamBreakSnap(FVector_NetQuantize SnapPoint);
    UFUNCTION(NetMulticast, Unreliable) void MulticastFistSlamFX(FVector_NetQuantize SlamOrigin, FVector_NetQuantizeNormal SlamNormal);
    UFUNCTION(NetMulticast, Unreliable) void MulticastChargeCue(uint8 CueType, FVector_NetQuantize Loc, FVector_NetQuantizeNormal Dir);
    UFUNCTION(NetMulticast, Unreliable) void MulticastChargeImpact(FVector_NetQuantize ImpactPoint, FVector_NetQuantizeNormal ImpactNormal, bool bHitActor, bool bArmedHit);

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BodyMID;
    float CurrentEyeGlow = 14.f;

    float BeamBreakElapsed = 0.f;
    ENurseState PrevBruteState = ENurseState::Idle;
    float ActiveBruteHitDuration = 1.15f;
    bool bHalvesSwapped = false;
    bool bHalvesFlung = false;
    bool bBreakSoundTriggered = false;
    bool bSlamFXTriggered = false;
    bool bNextArmedAttackSweep = false;
    uint8 HandledArmedAttackSerial = 0;

    TWeakObjectPtr<APawn> ChargeLockedTarget;
    FVector ChargeDirection = FVector::ForwardVector;
    FVector ChargeStartLoc = FVector::ZeroVector;
    FVector ChargePrevLoc = FVector::ZeroVector;
    uint16 ChargeMotionID = 0;
    float ChargeStateElapsed = 0.f;
    float ChargeCooldownRemaining = 0.f;
    float ChargeBlockedSeconds = 0.f;
    float ChargeStepDustAccum = 0.f;
    bool bChargeImpactConsumed = false;
};
