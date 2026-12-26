#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AKMFireLanceKineticComponent.generated.h"

class AFPSGAMECharacter;
class AStableRidingHorse;
class UAnimSequence;
class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
struct FHitResult;
struct FWeaponDamageParts;

USTRUCT()
struct FAKMFireLanceKineticState
{
    GENERATED_BODY()

    UPROPERTY() FString Instance;
    /** Peak flywheel speed in cm/s (held for 1.15 s, then decays at 450 cm/s^2). */
    UPROPERTY() float FlywheelSpeed = 0.f;
    /** Server clock until which FlywheelSpeed stays locked at peak. */
    UPROPERTY() double PeakHoldUntil = 0.;
    /** Cached authoritative tier (0..4) for low-bandwidth 3P/observer sync. */
    UPROPERTY() uint8 Tier = 0;
    /** 0..2 empowered Tier-4 Critical Jousting Lance shots granted by G-key Charge / Mounted Dragon Surge. */
    UPROPERTY() uint8 CriticalShots = 0;
    /** Server clock until which empowered CriticalShots remain active. */
    UPROPERTY() double CriticalUntil = 0.;
    /** Server clock until which foot/air Jet-Lance Charge is active (0.45 s). */
    UPROPERTY() double ChargeUntil = 0.;
    /** Server clock until which Mounted Horseback Dragon Surge is active (2.5 s). */
    UPROPERTY() double DragonSurgeUntil = 0.;
    /** Server clock until which G-key Jet-Lance Charge is on cooldown (7.5 s). */
    UPROPERTY() double CooldownUntil = 0.;
    /** Strictly server-incremented serial driving 1P/3P/Horse jet VFX & audio without late-join ghost blasts. */
    UPROPERTY() uint32 PulseSerial = 0;
    /** Increments on cooldown reduction (Tier 2+ kill refund or CDR) for QuickSlot ready flash. */
    UPROPERTY() uint32 SlotFlashSerial = 0;
    UPROPERTY() bool bLastPulseMounted = false;
    UPROPERTY() FVector_NetQuantizeNormal LastChargeDir = FVector::ForwardVector;
};

/** Authoritative + client-predicted Kinetic Jousting Flywheel & Jet-Lance Charge component
 *  for AKM Legendary Body "火长矛枪身系统" (iron_sturgeon_red_ridge, V2):
 *
 *  - Real-time 3D movement / sprint / slide / falling / mounted-horseback velocity feeds the
 *    copper furnace rotor flywheel with a 1.15 s peak hold window (solving ADS/counter-strafe speed drop).
 *  - Tiers 0..4 escalate bullet damage (+0/+25/+60/+105/+150%), armor pen (+0/+15/+30/+45/+60%),
 *    piercing (+0/+0/+1/+2/+4), crit chance/guarantee, toughness break, and Tier-4 4 m rear-exit
 *    molten breakthrough flame jet.
 *  - G-key "烈焰喷气突进": foot/air 9.5 m rocket-lance charge via EFPSMeleeMove::FireLanceJetCharge
 *    (ramming knockback + 200 poise + 2-round reserve refill + 1 Critical Lance Shot) OR mounted
 *    horseback 2.5 s "火龙冲锋" (+35% horse speed, 0 horse stamina drain, 2 Critical Lance Shots).
 *  - Dedicated Server Safe: triple DS guard skips all VFX/audio/MIDs cleanly. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UAKMFireLanceKineticComponent final : public UActorComponent
{
    GENERATED_BODY()

public:
    UAKMFireLanceKineticComponent();

    // ── Approved Design Draft Exact Constants ──
    static constexpr float MoveSpeedBonus = 0.08f;            // +8% passive move speed while equipped
    static constexpr float PeakHoldSeconds = 1.15f;           // 1.15 s flywheel peak hold
    static constexpr float FlywheelDecayPerSec = 450.f;       // 450 cm/s^2 smooth decay after hold

    static constexpr float Tier1SpeedCM = 300.f;              // 1 档 · 轻骑 (步行走射)
    static constexpr float Tier2SpeedCM = 480.f;              // 2 档 · 突袭 (疾跑/跳跃)
    static constexpr float Tier3SpeedCM = 750.f;              // 3 档 · 驰骋 (滑铲/俯冲/策马)
    static constexpr float Tier4SpeedCM = 1050.f;             // 4 档 · 临界骑枪 (极速滑铲/顶配策马/G键突进)
    static constexpr float HudBarMaxSpeedCM = 1200.f;

    static constexpr float Tier3CritChanceBonus = 35.f;       // 3 档额外 +35% 暴击率
    static constexpr float Tier4WeakpointCritDmgBonus = 0.40f;// 4 档弱点额外 +40% 暴击伤害
    static constexpr float Tier3ToughnessDamage = 120.f;      // 3 档破韧
    static constexpr float Tier4ToughnessDamage = 220.f;      // 4 档强破韧
    static constexpr float BreakthroughRangeCM = 400.f;       // 4.0 m 目标背后贯通熔焰喷流
    static constexpr float BreakthroughHalfAngleDeg = 28.f;
    static constexpr float BreakthroughDamageScale = 0.40f;   // 40% 枪弹伤害 + 魔攻混合火伤

    static constexpr float ChargeCooldown = 7.5f;             // G 键冷却 7.5 s
    static constexpr float KillCooldownRefund = 2.0f;         // 2 档及以上击杀返还 2.0 s 冷却
    static constexpr int32 ChargeRefillRounds = 2;            // G 键发动直补 2 发弹匣
    static constexpr float FootChargeDistanceCM = 950.f;      // 9.5 m 喷气骑枪突进
    static constexpr float FootChargeDuration = 0.45f;        // 0.45 s 高速突进 (~1350 cm/s 含峰值)
    static constexpr float FootChargePeakSpeedCM = 1350.f;
    static constexpr float FootChargeRamRadiusCM = 135.f;
    static constexpr float FootChargeRamToughness = 200.f;
    static constexpr float FootChargeRamKnockback = 520.f;
    static constexpr float FootCriticalWindow = 2.0f;         // 步战突进赋予 1 发临界弹 (2.0 s)
    static constexpr float MountedDragonDuration = 2.5f;      // 骑马「火龙冲锋」2.5 s
    static constexpr float MountedDragonSpeedScale = 1.35f;   // 马速 +35%
    static constexpr float MountedCriticalWindow = 3.5f;      // 骑马赋予 2 发临界弹 (3.5 s)
    static constexpr float ChargeMaxFovBoost = 8.5f;          // +8.5 deg 动态 FOV 冲刺张开
    static constexpr float LanceThrustPlayRate = 1.25f;       // 1.30s MW19 刺刀源 @ 1.25x = 1.04s (突刺峰值 0.18s 精准贴合 0.45s 喷气冲刺)

    static constexpr const TCHAR* SkillJetCharge = TEXT("akmFireLanceCharge");
    static constexpr const TCHAR* StatusCriticalLance = TEXT("akmFireLanceCrit");
    static constexpr const TCHAR* StatusDragonSurge = TEXT("akmFireLanceDragon");

    static constexpr const TCHAR* MachConeMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/SM_AKM_FireLance_MachCone.SM_AKM_FireLance_MachCone");
    static constexpr const TCHAR* MachConeMatPath  = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/M_AKM_FireLance_MachCone.M_AKM_FireLance_MachCone");
    static constexpr const TCHAR* RefractSheathMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/SM_AKM_FireLance_RefractSheath.SM_AKM_FireLance_RefractSheath");
    static constexpr const TCHAR* RefractSheathMatPath  = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/M_AKM_FireLance_HeatRefract.M_AKM_FireLance_HeatRefract");
    static constexpr const TCHAR* BreakthroughMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/SM_AKM_FireLance_Breakthrough.SM_AKM_FireLance_Breakthrough");
    static constexpr const TCHAR* BreakthroughMatPath  = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/M_AKM_FireLance_Breakthrough.M_AKM_FireLance_Breakthrough");
    static constexpr const TCHAR* JetPlumeMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/SM_AKM_FireLance_JetPlume.SM_AKM_FireLance_JetPlume");
    static constexpr const TCHAR* JetPlumeMatPath  = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/M_AKM_FireLance_JetPlume.M_AKM_FireLance_JetPlume");
    static constexpr const TCHAR* LanceTipNiagaraPath     = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/NS_AKM_FireLance_LanceTip.NS_AKM_FireLance_LanceTip");
    static constexpr const TCHAR* ChargeWakeNiagaraPath   = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/NS_AKM_FireLance_ChargeWake.NS_AKM_FireLance_ChargeWake");
    static constexpr const TCHAR* AfterburnerNiagaraPath  = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/NS_AKM_FireLance_Afterburner.NS_AKM_FireLance_Afterburner");
    static constexpr const TCHAR* RamImpactNiagaraPath    = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/NS_AKM_FireLance_RamImpact.NS_AKM_FireLance_RamImpact");
    static constexpr const TCHAR* BreakthroughNiagaraPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/NS_AKM_FireLance_Breakthrough.NS_AKM_FireLance_Breakthrough");

    static constexpr const TCHAR* ChargeCastSoundPath = TEXT("/Game/Skills/FireTornado20261128/Audio/S_FireTornado_Cast.S_FireTornado_Cast");
    static constexpr const TCHAR* ChargeWhooshSoundPath = TEXT("/Game/Skills/FireMagic20260921/S_FireMagicCast.S_FireMagicCast");
    static constexpr const TCHAR* BreakthroughSoundPath = TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered");
    static constexpr const TCHAR* RamImpactSoundPath = TEXT("/Game/Skills/Fireball/S_FireballImpact.S_FireballImpact");

    // ── Pure Combat Formula Helpers (Static, Deterministic) ──
    static bool Selected(const FString& Definition, const TMap<FString, FString>& Parts);
    static uint8 TierForSpeed(float SpeedCM);
    static double DamageScaleForTier(uint8 Tier);
    static float Penetration(float BasePen, uint8 Tier);
    static int32 ExtraTargets(uint8 Tier);
    static float ToughnessBonusForTier(uint8 Tier);
    static void ApplyPhysical(FWeaponDamageParts& Damage, uint8 Tier);

    // ── Equipment, Movement & Mobility Hooks ──
    void Equip(const FString& NewInstance);
    void HandleOwnerDeath();
    bool IsWeaponActiveForG() const;
    bool IsEquippedBarVisible() const { return IsWeaponActiveForG(); }
    static bool AllowsSprintSlideFire(const AFPSGAMECharacter* Char);
    float MoveSpeedMultiplier() const { return IsWeaponActiveForG() ? (1.f + MoveSpeedBonus) : 1.f; }
    bool IsJetChargeActive() const;
    bool IsJetChargeDashOpen() const;
    bool IsLanceThrustPresenting() const;
    double LanceThrustStartedAtWorldTime() const { return LanceThrustStartLocalTime; }
    void CancelThrustPresentation();
    float ChargeFOVDelta() const;
    /** Evaluates the 101-bone MW19 1P Bayonet Thrust skeletal clip (A = miss, D = hit)
     *  driving real shoulders, elbows, forearms, wrists, fingers & rifle.
     *  Blends cleanly to zero under ADS so iron-sight / optic alignment stays 100% pixel-true. */
    bool EvaluateLanceThrustPose(float AdsAlpha, UAnimSequence*& OutClip, float& OutSourceTime, float& OutAlpha, bool& OutIsHit) const;
    bool GetLanceThrustCameraState(int32& OutMW19Role, float& OutSourceTime) const;
    bool EvaluateLanceThrustViewmodel(float AdsAlpha, FVector& OutLoc, FQuat& OutRot) const;
    bool EvaluateLanceThrustCamera(float AdsAlpha, FVector& OutLoc, FRotator& OutRot, float& OutFovDelta) const;

    // ── Firing Snapshot & Post-Hit Authoritative Hooks ──
    uint8 CommitShot(const FString& Instance, bool* OutConsumedCritical = nullptr);
    void OnAuthoritativeWeaponHit(AActor* Victim, const FHitResult& Hit, const FVector& ShotDir,
        float ShotBaseDamage, uint8 KineticTier, bool bKilledTarget);

    // ── Active G-Key Jet-Lance Charge / Mounted Dragon Surge ──
    bool CanTriggerCharge() const;
    UFUNCTION(BlueprintCallable, Category = "AKM FireLance Kinetic") void Trigger();
    void ReduceCooldown(float Seconds, bool bNotifyFlash = false);
    /** Local client-only kinetic spark & shockwave burst for V-key bayonet contact (0 DS cost). */
    void SpawnBayonetContactSparkBurst(const FVector& ImpactPos, const FVector& ImpactNormal);

    // ── Live HUD / Rotor / Status Queries ──
    float LiveFlywheelSpeedCM() const;
    uint8 LiveKineticTier() const;
    float PeakHoldFraction() const;
    int32 LiveCriticalShots() const;
    float CriticalRemainingSeconds() const;
    float DragonSurgeRemainingSeconds() const;
    float CooldownRemainingSeconds() const;
    float CooldownFraction() const;
    uint32 SlotFlashRevision() const { return LocalState.SlotFlashSerial; }
    bool IsMountedDragonActive() const { return DragonSurgeRemainingSeconds() > 0.f; }
    void GetRotorTelemetry(float& OutSpinDegPerSec, float& OutCoreHeat01, float& OutMachAlpha, float& OutOverload01) const;

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Props) const override;
    virtual void TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UFUNCTION(Server, Reliable) void ServerTriggerJetCharge(FVector_NetQuantizeNormal ClientAimDir, bool bClientMounted);
    UFUNCTION(Client, Reliable) void ClientJetChargeRejected();
    UFUNCTION(Client, Reliable) void ClientNotifyRamImpact();
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlayRamImpact(FVector_NetQuantize10 ImpactPos, FVector_NetQuantizeNormal ImpactNormal);
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlayBreakthrough(FVector_NetQuantize10 ExitOrigin, FVector_NetQuantizeNormal ExitDir);

    bool ActivateJetChargeAuthority(const FVector& AimDir, bool bMountedHint);
    void ExecuteFootChargeStep(float DeltaSeconds, double Now);
    void SweepFootChargeRamAuthority(const FVector& Center, const FVector& Dir);
    void TriggerLocalRamHitSwitch(double Now);
    float SampleLiveSpeedCM() const;
    double ServerClock() const;
    const UColdSteelStatusModel* ResolveModel() const;
    bool HasNoAbilityCooldown() const;
    void PublishState(double Now, bool bForceNet = false);

    // ── Presentation (Client / Listen Host Only — 100% Skipped on Dedicated Server!) ──
    void LazyLoadAssets();
    void StartChargePresentation(const FVector& Dir, bool bMounted);
    void StopActiveChargeVFX();
    void TickPresentation(float DeltaSeconds, double Now);
    void SpawnBreakthroughLocal(const FVector& Origin, const FVector& Dir);
    void SpawnRamImpactLocal(const FVector& ImpactPos, const FVector& ImpactNormal, bool bPlayAudio);
    void TriggerTransientFlashLight(const FVector& WorldPos, float PeakIntensity, float Duration, float RadiusCM, const FLinearColor& Color);

    UFUNCTION() void OnRep_KineticState();
    UPROPERTY(ReplicatedUsing = OnRep_KineticState) FAKMFireLanceKineticState KineticState;

    FString ActiveInstance;
    FAKMFireLanceKineticState LocalState;

    // Active foot/air jet charge tracking (local owner + authority)
    bool bFootChargeMoving = false;
    bool bAirChargeUsed = false;
    FVector FootChargeDir = FVector::ForwardVector;
    float FootChargeElapsed = 0.f;
    float FootChargeMovedCM = 0.f;
    TSet<TWeakObjectPtr<AActor>> RamHitVictims;
    double AuthorityDashOpenUntil = 0.;

    // Prediction & late-join guards
    uint32 PresentedPulseSerial = 0;
    bool bReceivedInitialState = false;
    bool bLocalPredictedCharge = false;
    float CurrentFovBoost = 0.f;
    // 1P MW19 Bayonet Thrust skeletal state (A = miss -> D = hit; client-presentation only, 0 DS cost!)
    double LanceThrustStartClock = -100.;
    double LanceThrustStartLocalTime = -100.;
    bool bLanceThrustMounted = false;
    bool bLanceThrustHit = false;
    double LanceThrustHitClock = -100.;
    float LanceThrustHitStartSourceTime = 0.f;
    double RamImpactClock = -100.;
    double LastLocalRamImpactTime = -100.;

    // Loaded VFX/SFX/Anim assets (transient, client-only)
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BayonetMissAnim;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BayonetHitAnim;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> BreakthroughMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> BreakthroughMatAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> JetPlumeMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> JetPlumeMatAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ChargeWakeNiagaraAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> AfterburnerNiagaraAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> RamImpactNiagaraAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> BreakthroughNiagaraAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ChargeCastSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ChargeWhooshSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BreakthroughSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> RamImpactSound;
    bool bAssetsLoaded = false;

    // Pooled 4 m Breakthrough Plumes + 5-Emitter Thermobaric Niagara (max 4 resident, zero GC churn!)
    struct FBreakthroughSlot
    {
        float Age = -1.f;
        float Duration = 0.44f;
    };
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> BreakthroughComps;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BreakthroughMIDs;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> BreakthroughNiagaraComps;
    TArray<FBreakthroughSlot> BreakthroughStates;

    // Pooled Ram Impact Burst Niagara (max 4 resident, zero GC churn!)
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> RamImpactNiagaraComps;
    int32 RamImpactPoolCursor = 0;

    // Twin 3P / Foot-Charge Afterburner Jet Plumes + World-Space Charge Wake & Exhaust Niagara (recycled)
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> JetPlumeComps;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> JetPlumeMIDs;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ChargeWakeComp;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> AfterburnerNiagaraComp;
    double JetPlumeUntil = 0.;

    // Shared transient impact/breakthrough flash point light (NoShadow, ue5-lighting-workflow compliant!)
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> TransientFlashLight;
    float FlashLightAge = -1.f;
    float FlashLightDuration = 0.16f;
    float FlashLightPeakIntensity = 0.f;
    FLinearColor FlashLightColor = FLinearColor(1.f, 0.72f, 0.30f);
};
