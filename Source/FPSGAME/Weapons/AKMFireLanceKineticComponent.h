#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AKMFireLanceKineticComponent.generated.h"

class AFPSGAMECharacter;
class UAnimSequence;
class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
class UStaticMesh;
class UStaticMeshComponent;
struct FHitResult;

USTRUCT()
struct FAKMFireLanceKineticState
{
    GENERATED_BODY()

    UPROPERTY() FString Instance;
    /** Authoritative shot sequence for client/server heat dedup (prevents double-count or HUD flicker). */
    UPROPERTY() uint32 Sequence = 0;
    /** Accumulated furnace heat from sustained firing (0..100). */
    UPROPERTY() float HeatPoints = 0.f;
    /** Server clock after which HeatPoints begins cooling smoothly at HeatCoolPerSecond. */
    UPROPERTY() double CoolAt = 0.;
    /** Heat level snapshotted at G-key launch (drives active charge visuals & AOE scaling). */
    UPROPERTY() float ActiveChargeHeat = 0.f;
    /** Server clock until which foot/air Jet-Lance Charge is active (0.45 s). */
    UPROPERTY() double ChargeUntil = 0.;
    /** Server clock until which G-key Jet-Lance Charge is on cooldown (6.5 s). */
    UPROPERTY() double CooldownUntil = 0.;
    /** Strictly server-incremented serial driving charge start VFX/audio without late-join ghosts. */
    UPROPERTY() uint32 PulseSerial = 0;
    /** Strictly server-incremented serial driving impact detonation state sync. */
    UPROPERTY() uint32 DetonateSerial = 0;
    /** Increments on explicit cooldown reduction for QuickSlot ready flash. */
    UPROPERTY() uint32 SlotFlashSerial = 0;
    UPROPERTY() FVector_NetQuantizeNormal LastChargeDir = FVector::ForwardVector;
};

/** Authoritative + client-predicted Firing-Heat & Solid-Arrest Umbrella Blast component
 *  for AKM Legendary Body "火长矛枪身系统" (iron_sturgeon_red_ridge, V3):
 *
 *  - Sustained full-auto firing accumulates a 0..100 furnace heat gauge (+5/shot, 20 rounds to full,
 *    never locks firing, cools smoothly at 12/s after 3.0 s idle) driving the coaxial copper rotor
 *    and V4 helical muzzle flame intensity.
 *  - Active G-key "烈焰喷气突进" (foot / mid-air only, disabled while mounted; usable at any heat 0..100):
 *    dashes up to 9.5 m over 0.45 s via EFPSMeleeMove::FireLanceJetCharge without passing through
 *    hostile monsters.
 *  - Upon contacting ANY forward-blocking obstacle (hard surface, wall, normal/elite monster, or
 *    immovable Boss/Lord): arrests immediately, detonates a forward 90-degree umbrella small-range
 *    AOE (3.5 m radius) scaled by accumulated heat, knocks knockbackable targets outward (~3.4-4.6 m),
 *    rebounds the player backward (~2.8 m) via native multiplayer root-motion RecoilPush, switches
 *    1P bayonet anim to impact brace, and clears heat to 0.
 *  - Unobstructed full-distance dash retains 50% of snapshotted heat with no rebound/AOE.
 *  - Dedicated Server Safe: triple DS guard skips all VFX/audio/MIDs cleanly. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UAKMFireLanceKineticComponent final : public UActorComponent
{
    GENERATED_BODY()

public:
    UAKMFireLanceKineticComponent();

    // ── Approved Firing-Heat & Solid-Arrest Umbrella Blast Constants ──
    static constexpr float MoveSpeedBonus = 0.08f;               // +8% passive move speed while equipped
    static constexpr float EffectiveRangeCritDmgBonus = 0.50f;   // 有效射程内暴击伤害 +50%

    static constexpr float HeatMax = 100.0f;
    static constexpr float HeatPerShot = HeatMax / 30.0f;        // 连续开火 30 发满 100 热量（每发约 3.33，不锁枪）
    static constexpr float HeatWarm = 25.0f;                     // 25..59 升温（枪口火丝初现）
    static constexpr float HeatHot = 60.0f;                      // 60..89 炽热（强烈焰螺旋）
    static constexpr float HeatMaxGlow = 90.0f;                  // 90..100 满热过载（白金核焰）
    static constexpr double HeatCoolDelaySeconds = 3.0;          // 停火 3.0 s 后开始散热
    static constexpr double HeatCoolPerSecond = 12.0;            // 每秒散热 12 点

    static constexpr float ChargeCooldown = 6.5f;                // G 键冲锋冷却 6.5 s
    static constexpr float FootChargeDistanceCM = 950.f;         // 9.5 m 喷气骑枪突进
    static constexpr float FootChargeDuration = 0.45f;           // 0.45 s 高速突进
    static constexpr float UnobstructedHeatRetainRatio = 0.50f;  // 空冲未撞停保留 50% 热量
    static constexpr float KillHeatRefundRatio = 0.50f;          // 突刺击杀任意目标：刷新 CD 并返还 50% 过热条（50 点）

    static constexpr float UmbrellaRangeCM = 350.f;              // 3.5 m 前方伞形小范围 AOE
    static constexpr float UmbrellaHalfAngleDeg = 45.f;          // 左右各 45° = 90° 前向伞形
    static constexpr float UmbrellaCloseGraceCM = 115.f;         // 贴身撞击容差
    static constexpr float ChargeBaseFlat = 35.f;                // 基础兜底爆破值
    static constexpr float ChargeCharPhysScale = 3.20f;          // 主要：玩家角色面板物理攻击系数（Derived("atk")）
    static constexpr float ChargeWeaponPhysScale = 1.65f;        // 主要：玩家当前手持火长矛面板物理伤害系数
    static constexpr float ChargeMagicScale = 0.85f;             // 次要：玩家角色面板魔法攻击系数（Derived("matk")）
    static constexpr float ChargeHeatBaseScale = 0.60f;          // 0 热量保底倍率
    static constexpr float ChargeHeatLinearScale = 2.30f;        // 过热线性增幅系数（50% 热量约 2.08x）
    static constexpr float ChargeHeatOverloadQuad = 1.30f;       // 过载高热二次爆发系数（100% 满热过载 4.20x）
    static constexpr float ChargeHeatMaxScale = ChargeHeatBaseScale + ChargeHeatLinearScale + ChargeHeatOverloadQuad;
    static constexpr float ChargePenMin = 0.20f;                 // 0 热量穿透 20%
    static constexpr float ChargePenMax = 0.45f;                 // 100 满热过载穿透 45%
    static constexpr float ChargeToughnessMin = 110.f;           // 0 热破韧
    static constexpr float ChargeToughnessMax = 300.f;           // 100 满热强破韧

    static constexpr float PlayerReboundDistanceCM = 280.f;      // 撞停反向击退玩家 ~2.8 m
    static constexpr float TargetKnockbackMinCM = 340.f;         // 低热目标外推 ~3.4 m
    static constexpr float TargetKnockbackMaxCM = 460.f;         // 满热目标外推 ~4.6 m
    static constexpr float ChargeMaxFovBoost = 8.5f;             // +8.5 deg 动态 FOV 冲刺张开
    static constexpr float LanceThrustMissDuration = 1.12f;      // 对标 MW19 原厂刺刀横刺持枪节奏（蓄力后拉→清晰前刺→平端冲锋→稳重回位，枪身全程不掉出屏幕）
    static constexpr float LanceThrustHitPlayRate = 1.00f;       // 对标 MW19 原厂 1:1 命中贯刺/拔出节奏（约 1.07s，清晰可见细节）

    static constexpr const TCHAR* SkillJetCharge = TEXT("akmFireLanceCharge");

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
    static constexpr const TCHAR* ImpactSound1PPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/Audio/SW_AKM_FireLance_Impact_1P.SW_AKM_FireLance_Impact_1P");
    static constexpr const TCHAR* ImpactSound3DPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/Audio/SW_AKM_FireLance_Impact_3D.SW_AKM_FireLance_Impact_3D");
    static constexpr const TCHAR* ImpactAttenuationPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/Audio/ATT_AKM_FireLance_Impact_3D.ATT_AKM_FireLance_Impact_3D");
    static constexpr const TCHAR* ImpactConcurrencyPath = TEXT("/Game/Weapons/AKMIronSturgeon/KineticV2/Audio/CON_AKM_FireLance_Impact.CON_AKM_FireLance_Impact");
    static constexpr const TCHAR* MeleeHitFeedbackSoundPath = TEXT("/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick.S_MeleeHit_Quick");

    // ── Weapon Identification ──
    static bool Selected(const FString& Definition, const TMap<FString, FString>& Parts);

    // ── Equipment, Movement & Mobility Hooks ──
    void Equip(const FString& NewInstance);
    void HandleOwnerDeath();
    bool IsWeaponActiveForG() const;
    bool IsEquippedBarVisible() const { return IsWeaponActiveForG(); }
    bool IsMountedBlocked() const;
    static bool AllowsSprintSlideFire(const AFPSGAMECharacter* Char);
    float MoveSpeedMultiplier() const { return IsWeaponActiveForG() ? (1.f + MoveSpeedBonus) : 1.f; }
    bool IsJetChargeActive() const;
    bool IsJetChargeDashOpen() const;
    /** Invoked by server movement replay when EFPSMeleeMove::FireLanceJetCharge hits a solid obstacle or hostile pawn. */
    void NotifyServerMovementArrest(const FHitResult& BlockHit);
    bool IsLanceThrustPresenting() const;
    double LanceThrustStartedAtWorldTime() const { return LanceThrustStartLocalTime; }
    int32 LanceThrustStartedAtShotsFired() const { return LanceThrustStartShotsFired; }
    void CancelThrustPresentation();
    float ChargeFOVDelta() const;
    /** Evaluates the 101-bone MW19 1P Bayonet Thrust skeletal clip (A = miss, D = hit)
     *  driving real shoulders, elbows, forearms, wrists, fingers & rifle. */
    bool EvaluateLanceThrustPose(float AdsAlpha, UAnimSequence*& OutClip, float& OutSourceTime, float& OutAlpha, bool& OutIsHit, bool bIsAimingNow = false) const;
    bool GetLanceThrustCameraState(int32& OutMW19Role, float& OutSourceTime) const;
    bool EvaluateLanceThrustViewmodel(float AdsAlpha, FVector& OutLoc, FQuat& OutRot, bool bIsAimingNow = false) const;
    bool EvaluateLanceThrustCamera(float AdsAlpha, FVector& OutLoc, FRotator& OutRot, float& OutFovDelta) const;
    bool EvaluateLancePostProcess(float AdsAlpha, float& OutFringe, float& OutVignette, float& OutMotionBlur) const;
    bool IsVyronCameraActive() const;

    // ── Firing Heat Accumulation ──
    /** Accumulates firing heat once per shot sequence (deduplicated between client prediction & server launch). */
    float CommitShot(const FString& Instance, uint32 Sequence = 0);

    // ── Active G-Key Jet-Lance Charge (Foot / Mid-Air Only) ──
    bool CanTriggerCharge() const;
    UFUNCTION(BlueprintCallable, Category = "AKM FireLance Kinetic") void Trigger();
    void ReduceCooldown(float Seconds, bool bNotifyFlash = false);
    /** Local client-only kinetic spark & shockwave burst for V-key bayonet contact (0 DS cost). */
    void SpawnBayonetContactSparkBurst(const FVector& ImpactPos, const FVector& ImpactNormal);

    // ── Live HUD / Rotor Queries ──
    float LiveHeatPoints() const;
    float LiveHeatFraction() const { return FMath::Clamp(LiveHeatPoints() / HeatMax, 0.f, 1.f); }
    float ActiveChargeHeatPoints() const;
    uint8 LiveHeatStage() const;
    float CooldownRemainingSeconds() const;
    float CooldownFraction() const;
    uint32 SlotFlashRevision() const { return LocalState.SlotFlashSerial; }
    void GetRotorTelemetry(float& OutSpinDegPerSec, float& OutCoreHeat01, float& OutMachAlpha, float& OutOverload01, float* OutSurge01 = nullptr) const;

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Props) const override;
    virtual void TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    struct FHolsteredHeatEntry
    {
        float HeatPoints = 0.f;
        double CoolAt = 0.;
        double CooldownUntil = 0.;
    };

    UFUNCTION(Server, Reliable) void ServerTriggerJetCharge(FVector_NetQuantizeNormal ClientAimDir, uint32 ClientToken);
    UFUNCTION(Server, Reliable) void ServerReportChargeImpact(uint32 ClientToken, FVector_NetQuantize10 ImpactPos, FVector_NetQuantizeNormal ImpactNormal, AActor* DirectHitActor);
    UFUNCTION(Server, Reliable) void ServerReportChargeUnobstructed(uint32 ClientToken);
    UFUNCTION(Client, Reliable) void ClientJetChargeRejected();
    UFUNCTION(Client, Reliable) void ClientNotifyChargeArrest(uint32 ClientToken, FVector_NetQuantize10 BlastOrigin, FVector_NetQuantizeNormal BlastDir, float HeatFrac, bool bKilledReset, bool bHitTarget);
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlayUmbrellaBlast(FVector_NetQuantize10 BlastOrigin, FVector_NetQuantizeNormal BlastDir, float HeatFrac, bool bHitTarget);

    bool ActivateJetChargeAuthority(const FVector& AimDir, uint32 ClientToken);
    void ExecuteFootChargeStep(float DeltaSeconds, double Now);
    void SettleChargeImpactAuthority(const FVector& RawImpactPos, const FVector& RawImpactNormal, AActor* DirectHitActor);
    void FinishUnobstructedChargeAuthority();
    FVector ComputeSafeBlastOrigin(const FVector& RawImpactPos, const FVector& RawImpactNormal, const FVector& ChargeDir, bool bHitMonster) const;
    void TriggerLocalRamHitSwitch(double LocalNow);
    static float HeatPointsAt(const FAKMFireLanceKineticState& S, double Now);
    double ServerClock() const;
    double LocalAnimClock() const;
    const UColdSteelStatusModel* ResolveModel() const;
    bool HasNoAbilityCooldown() const;
    void PublishState(double Now, bool bForceNet = false);

    // ── Presentation (Client / Listen Host Only — 100% Skipped on Dedicated Server!) ──
    void LazyLoadAssets();
    void StartChargePresentation(const FVector& Dir, float HeatFrac);
    void StopActiveChargeVFX(bool bCancelThrust = true);
    void TickVyronCameraSignals(float DeltaSeconds, double LocalNow);
    void TickPresentation(float DeltaSeconds, double Now);
    void SpawnUmbrellaBlastLocal(const FVector& BlastOrigin, const FVector& BlastDir, float HeatFrac, bool bPlayAudio, bool bHitTarget = false);
    void PlayMeleeTargetHitFeedbackLocal(const FVector& HitPos, float HeatFrac);
    void SpawnRamImpactLocal(const FVector& ImpactPos, const FVector& ImpactNormal, bool bPlayAudio);
    void TriggerTransientFlashLight(const FVector& WorldPos, float PeakIntensity, float Duration, float RadiusCM, const FLinearColor& Color);

    UFUNCTION() void OnRep_KineticState();
    UPROPERTY(ReplicatedUsing = OnRep_KineticState) FAKMFireLanceKineticState KineticState;

    FString ActiveInstance;
    FAKMFireLanceKineticState LocalState;
    TMap<FString, FHolsteredHeatEntry> HolsteredHeat;
    uint32 LastCommittedShotSeq = 0;

    // Active foot/air jet charge tracking (local owner + authority)
    bool bFootChargeMoving = false;
    bool bAirChargeUsed = false;
    bool bChargePendingSettlement = false;
    bool bChargeImpactSettled = false;
    uint32 LocalChargeTokenCounter = 0;
    uint32 ActiveChargeToken = 0;
    float ActiveChargeHeatSnapshot = 0.f;
    FVector FootChargeDir = FVector::ForwardVector;
    float FootChargeElapsed = 0.f;
    float FootChargeMovedCM = 0.f;
    double AuthorityDashOpenUntil = 0.;

    // Prediction & late-join guards
    uint32 PresentedPulseSerial = 0;
    uint32 PresentedDetonateSerial = 0;
    bool bReceivedInitialState = false;
    bool bLocalPredictedCharge = false;
    bool bLocalPredictedArrest = false;
    float CurrentFovBoost = 0.f;

    // 1P MW19 Bayonet Thrust skeletal state (accelerated 3-phase hybrid fluid curve -> D impact brace)
    double LanceThrustStartLocalTime = -100.;
    int32 LanceThrustStartShotsFired = 0;
    bool bLanceThrustHit = false;
    double LanceThrustHitLocalTime = -100.;
    float LanceThrustHitStartSourceTime = 0.f;
    double RamImpactLocalTime = -100.;
    double LastLocalBlastTime = -100.;
    double LastLocalMeleeHitSoundTime = -100.;

    // Delta Force Vyron-style 4-stage propulsion camera, dynamic turning roll & screen-edge PP state (1P client-only!)
    double ChargeStartLocalTime = -100.;
    double ChargeEndLocalTime = -100.;
    bool bChargeEndedByImpact = false;
    bool bVyronChargeWasActive = false;
    float VyronImpactYawSign = 1.f;
    float VyronDynamicRollDeg = 0.f;
    float VyronFovV = 0.f;
    float VyronCamZ = 0.f;
    float VyronCamX = 0.f;
    float VyronCamPitch = 0.f;
    float VyronCamRoll = 0.f;
    float VyronCamYaw = 0.f;
    float VyronFringe = 0.f;
    float VyronVignette = 0.f;
    float VyronMotionBlur = 0.f;
    float LastControlYawDeg = 0.f;
    bool bHasLastControlYaw = false;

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
    UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSound1P;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSound3D;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> ImpactAttenuation;
    UPROPERTY(Transient) TObjectPtr<USoundConcurrency> ImpactConcurrency;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MeleeHitFeedbackSound;
    bool bAssetsLoaded = false;

    // Pooled 90-deg Umbrella Flame Lobes (max 6 resident = 2 concurrent 3-lobe umbrella blasts, zero GC churn!)
    struct FUmbrellaLobeSlot
    {
        float Age = -1.f;
        float Duration = 0.96f;
        float TargetLengthScale = 0.85f;
        float TargetWidthScale = 1.05f;
    };
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> BreakthroughComps;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BreakthroughMIDs;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> BreakthroughNiagaraComps;
    TArray<FUmbrellaLobeSlot> BreakthroughStates;

    // Pooled Ram Impact Burst Niagara (max 4 resident, zero GC churn!)
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> RamImpactNiagaraComps;
    int32 RamImpactPoolCursor = 0;

    // Twin 3P / Foot-Charge Afterburner Jet Plumes + World-Space Charge Wake + 1P Peripheral Edge Streaks (recycled)
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> JetPlumeComps;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> JetPlumeMIDs;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ChargeWakeComp;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> PeripheralDashNiagaraComp;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> AfterburnerNiagaraComp;
    double JetPlumeUntil = 0.;

    // Shared transient impact flash point light (NoShadow, ue5-lighting-workflow compliant!)
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> TransientFlashLight;
    float FlashLightAge = -1.f;
    float FlashLightDuration = 0.24f;
    float FlashLightPeakIntensity = 0.f;
    FLinearColor FlashLightColor = FLinearColor(1.f, 0.72f, 0.30f);
};
