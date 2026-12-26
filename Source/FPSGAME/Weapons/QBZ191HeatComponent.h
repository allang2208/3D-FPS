#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "QBZ191HeatComponent.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMeshComponent;
class UNiagaraComponent;
class UNiagaraSystem;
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
    UPROPERTY() float Points = 0.f;
    UPROPERTY() double CoolAt = 0.;
    UPROPERTY() bool bReloading = false;
    /** 0..6 overlimit molten shots fired after reaching 100 heat. */
    UPROPERTY() uint8 OverlimitShots = 0;
    /** > Now => 2.2 s forced overheat vent lockout (firing blocked, no buff). */
    UPROPERTY() double ForcedLockUntil = 0.;
    /** > Now => 4.0 s post-vent Quench Temper (130% RoF, half heat/shot, steel-blue sheen). */
    UPROPERTY() double QuenchUntil = 0.;
    /** > Now => 6.0 s G-key thermal vortex vent cooldown. */
    UPROPERTY() double VentCooldownUntil = 0.;
    /** > Now => 0.55 s brief active vent muzzle release window (blocks firing, never movement). */
    UPROPERTY() double VentActionUntil = 0.;
    /** Increments on each active or forced vent release to drive 1P/3P VFX + SFX cleanly. */
    UPROPERTY() uint32 VentPulseSerial = 0;
    /** Increments on explicit cooldown reduction for QuickSlot pulse feedback. */
    UPROPERTY() uint32 SlotFlashSerial = 0;
    UPROPERTY() bool bLastVentForced = false;
    UPROPERTY() bool bLastVentMolten = false;
    UPROPERTY() FVector_NetQuantize10 LastVentOrigin = FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantizeNormal LastVentDir = FVector::ForwardVector;
};

UCLASS()
class FPSGAME_API UQBZ191HeatComponent final : public UActorComponent
{
    GENERATED_BODY()
public:
    UQBZ191HeatComponent();

    // ── Approved Plan A: 《熔旋过热 × G 键急冷泄压循环》 Exact Design Constants ──
    static constexpr float PointsPerShot = 4.f;
    static constexpr float QuenchPointsPerShot = 2.f;
    static constexpr float Warm = 50.f;                   // 50..89 炽红旋热
    static constexpr float Hot = 90.f;                    // 90..100 白炽临熔
    static constexpr float Full = 100.f;
    static constexpr int32 MaxOverlimitShots = 6;         // 满热 100 后可强打 6 发超限熔芯弹
    static constexpr float ForcedLockSeconds = 2.2f;      // 第 6 发打满未泄压强制排汽冷却 2.2 s
    static constexpr double CoolAfter = 3.;               // 停火 3 s 后开始散热
    static constexpr double LossPerSecond = 12.;          // 每秒散热 12 点

    static constexpr double ColdRate = 1.15;              // 常规 / 炽红 / 白炽均保持 115%（不再掉射速！）
    static constexpr double QuenchRate = 1.30;            // 4 s 急冷淬火期间 130% 射速
    static constexpr float QuenchDuration = 4.0f;

    static constexpr double WarmDamageScale = 1.18;       // 50..89: +18% 物理伤害
    static constexpr double HotDamageScale = 1.35;        // 90..100: +35% 物理伤害
    static constexpr float WarmPenetration = 0.35f;       // 50..89: +35% 物理护甲穿透
    static constexpr float HotPenetration = 0.50f;        // 90..100: +50% 物理护甲穿透
    static constexpr float OverlimitCritChanceBonus = 20.f; // 超限 6 发额外 +20% 暴击率
    static constexpr float ScorchShredSeconds = 5.0f;
    static constexpr float SlagSplashRadiusCM = 180.f;    // 1.8 m 熔渣飞溅
    static constexpr float SlagSplashDamageScale = 0.35f; // 35% 火焰魔法溅射

    static constexpr float VentMinHeat = 50.f;
    static constexpr float VentCooldown = 6.0f;
    static constexpr float VentActionLockSeconds = 0.55f;
    static constexpr float VentWarmRefillRatio = 0.40f;   // 50..89 泄压补弹 40%
    static constexpr float VentMoltenRefillRatio = 0.75f; // 90..100 临熔泄压补弹 75%
    static constexpr float VentConeRangeCM = 550.f;       // 5.5 m 热旋冲击波
    static constexpr float VentConeHalfAngleDeg = 27.5f;  // 55° 总张角
    static constexpr float VentToughnessDamage = 180.f;
    static constexpr float VentKnockbackSpeed = 480.f;
    static constexpr float VentFireVulnBonus = 0.20f;
    static constexpr float VentFireVulnSeconds = 4.0f;
    static constexpr float VentBurnDetonateScale = 1.50f; // 150% 一次性引爆灼烧

    static constexpr const TCHAR* SkillThermalVent = TEXT("qbz191ThermalVent");
    static constexpr const TCHAR* StatusQuench = TEXT("qbz191Quench");
    static constexpr const TCHAR* StatusHeatLock = TEXT("qbz191HeatLock");
    static constexpr const TCHAR* StatusScorchShred = TEXT("qbz191ScorchShred");

    static constexpr const TCHAR* EndTag = TEXT("QBZ191HeatEnd");
    static constexpr const TCHAR* SpiralPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_SpiralHeat.M_SpiralHeat");
    static constexpr const TCHAR* CrownPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_MoltenCrown.M_MoltenCrown");
    static constexpr const TCHAR* VortexMeshPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/SM_QBZ191_ThermalVortex.SM_QBZ191_ThermalVortex");
    static constexpr const TCHAR* VortexMatPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_QBZ191_ThermalVortex.M_QBZ191_ThermalVortex");
    static constexpr const TCHAR* SlagMeshPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/SM_QBZ191_SlagBurst.SM_QBZ191_SlagBurst");
    static constexpr const TCHAR* SlagMatPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_QBZ191_SlagBurst.M_QBZ191_SlagBurst");
    static constexpr const TCHAR* SteamPath = TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/VFX/NS_HH_WhiteSteam.NS_HH_WhiteSteam");
    static constexpr const TCHAR* VentCastSoundPath = TEXT("/Game/Skills/FireTornado20261128/Audio/S_FireTornado_Cast.S_FireTornado_Cast");
    static constexpr const TCHAR* VentPopSoundPath = TEXT("/Game/Skills/FireMagic20260921/S_FireMagicCast.S_FireMagicCast");
    static constexpr const TCHAR* ForcedVentSoundPath = TEXT("/Game/Skills/FireTornado20261128/Audio/S_FireTornado_End.S_FireTornado_End");
    static constexpr const TCHAR* SlagSoundPath = TEXT("/Game/Skills/Fireball/S_FireballImpact.S_FireballImpact");
    static constexpr const TCHAR* DetonateSoundPath = TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered");

    static int32 ExtraTargets(uint8 Points) { return Points >= Warm ? 1 : 0; }
    static float Penetration(float Base, uint8 Points)
    {
        const float Bonus = Points >= Hot ? HotPenetration : Points >= Warm ? WarmPenetration : 0.f;
        return Bonus > 0.f ? FMath::Clamp(Base + Bonus, 0.f, 1.f) : Base;
    }
    static bool Selected(const FString& Definition, const TMap<FString, FString>& Parts);
    static void ApplyPhysical(FWeaponDamageParts& Damage, uint8 Points);

    void Equip(const FString& NewInstance);
    uint8 Commit(const FString& Instance, uint32 Sequence = 0, bool* OutOverlimit = nullptr);
    double IntervalScale(const FString& Instance) const;
    bool IsFiringBlocked(const FString& Instance) const;
    void RefreshArt();
    void HandleOwnerDeath();

    // ── Active G-Key Thermal Vortex Vent ──
    bool IsWeaponActiveForG() const;
    bool IsEquippedBarVisible() const;
    bool CanTriggerVent() const;
    UFUNCTION(BlueprintCallable, Category = "QBZ191 Overheat") void Trigger();
    bool ActivateThermalVentAuthority(bool bForcedAutoTurret = false);
    void ReduceCooldown(float Seconds, bool bNotifyFlash = false);

    // ── Authoritative On-Hit Thermal Effects (50+ Scorch/Burn, 90+ 1.8m Slag Splash) ──
    void OnAuthoritativeWeaponHit(AActor* Victim, const FHitResult& Hit, float ShotBaseDamage, uint8 HeatPoints, bool bOverlimit);

    // ── Live HUD / Status Queries ──
    float LiveHeatPoints() const;
    int32 LiveOverlimitShots() const;
    float QuenchRemainingSeconds() const;
    float ForcedLockRemainingSeconds() const;
    float CooldownRemainingSeconds() const;
    float CooldownFraction() const;
    uint32 SlotFlashRevision() const { return Current.SlotFlashSerial; }
    bool IsQuenchActive() const { return QuenchRemainingSeconds() > 0.f; }
    bool IsForcedLockActive() const { return ForcedLockRemainingSeconds() > 0.f; }

    /** Editor/QA visual override for deterministic headless UE 5.8 D3D12 verification of all 4 thermal stages. */
    void ForceAuditVisualState(float HeatPts, int32 OverlimitCount, float QuenchAlpha, bool bPlayVortex, bool bPlaySteam);

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Props) const override;
    virtual void TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UFUNCTION(Server, Reliable) void ServerTriggerThermalVent();
    UFUNCTION(Client, Reliable) void ClientThermalVentRejected();
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlaySlagBurst(FVector_NetQuantize10 ImpactPoint, bool bDetonation);

    FString ActiveInstance;
    FQBZ191ThermalSample Current;
    TMap<FString, FQBZ191ThermalSample> Holstered;
    double LastClock() const;
    static float PointsAt(const FQBZ191ThermalSample& Sample, double Now);
    bool Reloading(double Now) const;
    const UColdSteelStatusModel* ResolveModel() const;
    bool HasNoAbilityCooldown() const;
    void Publish(double Now, bool bForceNet = false);
    void ExecuteThermalVortexConeAuthority(const FVector& Origin, const FVector& Forward, float VentedPoints, bool bWasMolten);
    void ResolveMuzzlePose(FVector& OutOrigin, FVector& OutForward) const;

    // ── Presentation (Client / Listen Host Only — 100% Skipped on Dedicated Server!) ──
    void ResetVisual();
    void UpdateVisual(float Points, float DeltaSeconds, double Now);
    void ClearArt();
    void BindArt();
    void ApplyParams(float HeatLevel, float OverlimitLevel, float QuenchLevel, float AdsDim);
    void LazyLoadVFX();
    void StartVentPresentation(const FVector& Origin, const FVector& Forward, bool bForced, bool bMolten);
    void TickVentPresentation(float DeltaSeconds, double Now);
    void SpawnSlagBurstLocal(const FVector& Point, bool bDetonation);
    void StopSteamJets();
    void StopActiveVentVFX();
    void UpdateSteamJets(double Now, float Intensity, float AimDim);

    UFUNCTION() void OnRep_Thermal();
    UPROPERTY(ReplicatedUsing = OnRep_Thermal) FQBZ191ThermalSample Thermal;

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Spiral;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Crown;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> VortexMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> VortexMatAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> SlagMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SlagMatAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SteamAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> VentCastSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> VentPopSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ForcedVentSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SlagSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DetonateSound;
    bool bAssetsLoaded = false;

    struct FLayer
    {
        TWeakObjectPtr<UMeshComponent> Mesh;
        int32 Index = INDEX_NONE;
        bool bCap = false;
    };
    TArray<FLayer> Bindings;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInterface>> Previous;

    // Active Vortex Cone Mesh (transient, recycled per vent)
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> VortexMeshComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> VortexMID;
    float VortexAge = -1.f;
    float VortexDuration = 0.55f;
    bool bVortexFirstPerson = false;

    // Twin Lateral Carbon-Shroud Pressurized Steam Jets (recycled)
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> SteamJets;
    double SteamEmitUntil = 0.;
    bool bSteamEmitting = false;

    // Pooled Slag / Burn-Detonation Burst Rings (max 4 resident, zero GC churn!)
    struct FSlagSlotState
    {
        float Age = -1.f;
        float Duration = 0.34f;
        float TargetScale = 1.8f;
        bool bDetonation = false;
    };
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> SlagComps;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> SlagMIDs;
    TArray<FSlagSlotState> SlagStates;

    uint32 PresentedVentSerial = 0;
    bool bReceivedInitialThermal = false;
    bool bLocalPredictedForcedLock = false;
    float Target = 0.f;
    float Shown = 0.f;
    float ShownOverlimit = 0.f;
    float ShownQuench = 0.f;
    float ShownAdsDim = -1.f;
    bool bRefreshArt = false;
    bool bAuditOverride = false;
    float AuditHeat = 0.f;
    int32 AuditOverlimit = 0;
    float AuditQuench = 0.f;
    bool bAuditSteam = false;
};
