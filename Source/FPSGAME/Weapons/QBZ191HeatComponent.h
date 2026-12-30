#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "QBZ191HeatComponent.generated.h"

class AFPSGAMECharacter;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMeshComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USkinnedMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
class UColdSteelStatusModel;
struct FHitResult;
struct FWeaponDamageParts;

// Authoritative replicated thermal sample (event-driven, zero high-frequency Tick RPCs).
USTRUCT()
struct FQBZ191ThermalSample
{
    GENERATED_BODY()

    UPROPERTY() FString Instance;
    UPROPERTY() uint32 Sequence = 0;
    /** Accumulated barrel heat (0..100). Never cleared on reload or weapon switch; cools naturally over time. */
    UPROPERTY() float Points = 0.f;
    /** Server clock after which Points begins natural cooling at LossPerSecond. */
    UPROPERTY() double CoolAt = 0.;
    /** True after reaching 100 heat until natural cooling drops below OverloadExitThreshold (85). */
    UPROPERTY() bool bOverloadActive = false;
    /** Strictly server-incremented serial fired once on entering 100-heat Overload (drives ignition blade burst + SFX). */
    UPROPERTY() uint32 OverloadPulseSerial = 0;
};

/** Authoritative + client-predicted Thermal Overclock & Automatic Overload component
 *  for QBZ-191 Legendary Body "碳纤维螺旋过热系统" (qbz191_obsidian_system, V3):
 *
 *  - No G-key active skill, no forced firing lockout, no reload/holster heat reset.
 *  - Every shot adds +5 heat (20 shots -> 100 full heat).
 *  - After 4.0 s without firing, cools naturally at -10/s (continues cooling normally during reloads & while holstered).
 *  - Fire rate scales linearly with live heat: +0% at 0 heat -> +50% at 100 heat (IntervalScale = 1 / (1 + 0.5 * H/100)).
 *  - Reaching 100 heat automatically enters Overload state (hysteresis exit below 85 heat):
 *      +30% sustained fire recoil, -25% weapon stability, +25% physical armor penetration,
 *      supersonic lateral carbon-shroud gas-blade ignition burst, sustained Overload vent sparks & molten tracers.
 *  - Dedicated Server Safe: triple DS guard skips all VFX, MIDs, point lights, and audio cleanly. */
UCLASS()
class FPSGAME_API UQBZ191HeatComponent final : public UActorComponent
{
    GENERATED_BODY()

public:
    UQBZ191HeatComponent();

    // ── Approved V3 Thermal Overclock & Automatic Overload Constants ──
    static constexpr float PointsPerShot = 5.f;                 // 20 发满 100 热度
    static constexpr float Warm = 25.f;                         // 25+ 枪管升温视觉与热雾初现
    static constexpr float Hot = 85.f;                          // 85 为过载退出滞回阈值（低于 85 退出过载）
    static constexpr float OverloadExitThreshold = 85.f;
    static constexpr float Full = 100.f;                        // 100 自动进入过载
    static constexpr double CoolAfter = 4.0;                    // 停火 4.0 s 后开始自然降温
    static constexpr double LossPerSecond = 10.0;               // 每秒自然降温 10 点

    static constexpr double MaxFireRateBonus = 0.50;            // 0 -> 100 热度线性提速，满热射速 +50%
    static constexpr double FastestIntervalScaleValue = 1.0 / (1.0 + MaxFireRateBonus);
    static constexpr float OverloadRecoilMultiplier = 1.30f;    // 过载后坐力 +30%
    static constexpr float OverloadStabilityMultiplier = 0.75f; // 过载稳定性 -25%
    static constexpr float OverloadArmorPenetration = 0.25f;    // 过载附加 +25% 物理护甲穿透

    static constexpr float OverloadBurstDuration = 0.46f;       // 触发 100 过载瞬间超音速侧排气刃爆发时长
    static constexpr float CooldownSmokeTailSeconds = 3.5f;

    static constexpr const TCHAR* StatusOverload = TEXT("qbz191Overload");
    static constexpr const TCHAR* EndTag = TEXT("QBZ191HeatEnd");

    static constexpr const TCHAR* SpiralPath             = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_SpiralHeat.M_SpiralHeat");
    static constexpr const TCHAR* CrownPath              = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_MoltenCrown.M_MoltenCrown");
    static constexpr const TCHAR* HeatSheathMeshPath     = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/SM_QBZ191_HeatSheath.SM_QBZ191_HeatSheath");
    static constexpr const TCHAR* HeatSheathMatPath      = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_QBZ191_HeatSheath.M_QBZ191_HeatSheath");
    static constexpr const TCHAR* OverloadBladesMeshPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/SM_QBZ191_OverloadBlades.SM_QBZ191_OverloadBlades");
    static constexpr const TCHAR* OverloadBladesMatPath  = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_QBZ191_OverloadBlades.M_QBZ191_OverloadBlades");
    static constexpr const TCHAR* ThermalRiseNiagaraPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/NS_QBZ191_BarrelThermalRise.NS_QBZ191_BarrelThermalRise");
    static constexpr const TCHAR* OverloadJetNiagaraPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/NS_QBZ191_OverloadJetSparks.NS_QBZ191_OverloadJetSparks");
    static constexpr const TCHAR* OverloadSustainedPath  = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/NS_QBZ191_OverloadSustained.NS_QBZ191_OverloadSustained");
    static constexpr const TCHAR* OverloadIgniteSfxPath  = TEXT("/Game/Skills/FireMagic20260921/S_FireMagicCast.S_FireMagicCast");
    static constexpr const TCHAR* OverloadHissSfxPath    = TEXT("/Game/Skills/FireTornado20261128/Audio/S_FireTornado_Cast.S_FireTornado_Cast");

    // ── Static Contract Helpers (Zero extra target pierce / zero extra base phys damage in V3!) ──
    static int32 ExtraTargets(uint8 /*Points*/) { return 0; }
    static void ApplyPhysical(FWeaponDamageParts& /*Damage*/, uint8 /*Points*/) {}
    static float Penetration(float Base, bool bOverloaded)
    {
        return bOverloaded ? FMath::Clamp(Base + OverloadArmorPenetration, 0.f, 1.f) : Base;
    }
    static float Penetration(float Base, uint8 Points)
    {
        return Points >= uint8(Full) ? FMath::Clamp(Base + OverloadArmorPenetration, 0.f, 1.f) : Base;
    }
    static bool Selected(const FString& Definition, const TMap<FString, FString>& Parts);
    static float RecoilMultiplierFor(const AFPSGAMECharacter* Character);
    static float StabilityMultiplierFor(const AFPSGAMECharacter* Character);

    void Equip(const FString& NewInstance);
    /** Commits one paid shot (+5 heat). OutOverload receives true if this shot is fired in Overload (100 enter / >=85 hysteresis). */
    uint8 Commit(const FString& Instance, uint32 Sequence = 0, bool* OutOverload = nullptr);
    /** Live fire interval multiplier: 1.0 at 0 heat -> 1/1.50 (0.6667) at 100 heat. */
    double IntervalScale(const FString& Instance) const;
    /** Server-side fastest allowed fire interval multiplier (prevents RTT jitter rejections during rapid RoF ramp). */
    double FastestIntervalScale(const FString& Instance) const;
    bool IsFiringBlocked(const FString& /*Instance*/) const { return false; }
    void RefreshArt();
    void HandleOwnerDeath();

    // ── No G-Key Active Skill in V3 (keeps clean HUD bar visibility query) ──
    bool IsWeaponActiveForG() const { return false; }
    bool IsEquippedBarVisible() const;

    // ── Live HUD / Status / Combat Queries ──
    float LiveHeatPoints() const;
    float LiveFireRateBonusPercent() const;
    bool IsOverloadActive() const;
    float OverloadHoldRemainingSeconds() const;
    float OverloadHoldMaxSeconds() const;

    /** Editor/QA visual override for deterministic headless UE 5.8 D3D12 verification & GIF capture. */
    void ForceAuditVisualState(float HeatPts, bool bOverload, float BurstAlpha, float ShotPulseAlpha, float CoolSmokeAlpha);

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Props) const override;
    virtual void TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    FString ActiveInstance;
    FQBZ191ThermalSample Current;
    TMap<FString, FQBZ191ThermalSample> Holstered;

    double LastClock() const;
    static float PointsAt(const FQBZ191ThermalSample& Sample, double Now);
    static bool IsOverloadedAt(const FQBZ191ThermalSample& Sample, double Now);
    const UColdSteelStatusModel* ResolveModel() const;
    void Publish(double Now, bool bForceNet = false);

    // ── Presentation (Client / Listen Host Only — 100% Skipped on Dedicated Server!) ──
    USkinnedMeshComponent* ResolveLiveWeaponHost(bool& OutFirstPerson) const;
    void ResetVisual();
    void UpdateVisual(float Points, bool bOverloaded, float DeltaSeconds, double Now);
    void ClearArt();
    void BindArt();
    void ApplyParams(float HeatLevel, float OverloadLevel, float ShotPulseLevel, float AdsDim);
    void LazyLoadVFX();
    void TriggerOverloadIgnitionPresentation(double Now);
    void UpdateVFXRig(float Heat01, bool bOverloaded, float DeltaSeconds, double Now, float AdsDim);
    void StopAllVFX();

    UFUNCTION() void OnRep_Thermal();
    UPROPERTY(ReplicatedUsing = OnRep_Thermal) FQBZ191ThermalSample Thermal;

    // Barrel & Crown Overlay MIDs (reusing existing 4K T_QBZ191_HeatMask)
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Spiral;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Crown;

    // Loaded V3 VFX / Audio Assets (transient, client-only)
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> HeatSheathMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> HeatSheathMatAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> OverloadBladesMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> OverloadBladesMatAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ThermalRiseNiagaraAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> OverloadJetNiagaraAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> OverloadSustainedAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> OverloadIgniteSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> OverloadHissSound;
    bool bAssetsLoaded = false;

    struct FLayer
    {
        TWeakObjectPtr<UMeshComponent> Mesh;
        int32 Index = INDEX_NONE;
        bool bCap = false;
    };
    TArray<FLayer> Bindings;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInterface>> Previous;

    // Conformal Barrel Heat-Haze Sheath + 4-Pair Swept Supersonic Overload Gas-Blades (attached to WPN_root @ 0.01 scale)
    TWeakObjectPtr<USkinnedMeshComponent> VFXBoundHost;
    bool bVFXBoundFirstPerson = false;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HeatSheathComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HeatSheathMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> OverloadBladesComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> OverloadBladesMID;

    // 3 Dedicated V3 Niagara Components (World-space positioned from WPN_root @ 1.0 scale)
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> BarrelThermalNiagara;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> OverloadBurstNiagara;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> OverloadSustainedNiagara;

    // Subtle 1P-only NoShadow Warm Barrel Light (ue5-lighting-workflow compliant)
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> BarrelGlowLight;

    uint32 NextOverloadPulseSerial = 0;
    uint32 PresentedOverloadSerial = 0;
    uint32 LastVisualShotSeq = 0;
    bool bReceivedInitialThermal = false;
    bool bLocalPredictedOverloadPulse = false;
    bool bNotifiedOverloadTile = false;

    // Dirty-check caches for 120 Hz zero-churn MID / Niagara / RimLight updates
    float LastSheathHeat = -1.f;
    float LastSheathOverload = -1.f;
    float LastSheathAds = -1.f;
    float LastBladesBurst = -1.f;
    float LastBladesOverload = -1.f;
    float LastBladesShot = -1.f;
    float LastBladesAds = -1.f;
    float LastThermalHeat = -1.f;
    float LastThermalOverload = -1.f;
    float LastThermalSmoke = -1.f;
    float LastThermalAds = -1.f;
    float LastSustainedShot = -1.f;
    float LastSustainedAds = -1.f;
    float LastGlowIntensity = -1.f;
    void ResetVFXDirtyCaches();
    void NotifyOverloadStatusIfChanged(bool bOverloaded);

    float Target = 0.f;
    float Shown = 0.f;
    float ShownOverload = 0.f;
    float ShownShotPulse = 0.f;
    float ShownAdsDim = -1.f;
    float ShotPulse = 0.f;
    float OverloadBurstAge = -1.f;
    double LastShotClientTime = -100.;
    bool bRefreshArt = false;

    // Deterministic Headless QA Override
    bool bAuditOverride = false;
    float AuditHeat = 0.f;
    bool bAuditOverload = false;
    float AuditBurst = 0.f;
    float AuditShotPulse = 0.f;
    float AuditCoolSmoke = 0.f;
};
