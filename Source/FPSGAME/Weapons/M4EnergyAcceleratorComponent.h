#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "M4EnergyAcceleratorComponent.generated.h"

class UAudioComponent;
class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

USTRUCT()
struct FM4EnergyMeshMIDSet
{
    GENERATED_BODY()
    TWeakObjectPtr<USkeletalMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PlasmaCore;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ArcLightning;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Accents;
    float LastSurge = -1.f;
    float LastCharge = -1.f;
    float LastSemi = -1.f;
    float LastHold = -1.f;
    float LastAdsDim = -1.f;
};

USTRUCT()
struct FM4EnergyRailTrailSlot
{
    GENERATED_BODY()
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MID;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ImpactLight;
    bool bActive = false;
    bool bFirstPersonOrigin = false;
    float Age = 0.f;
    float LengthM = 10.f;
    float ChargeScale = 0.f;
};

/** Replicated gameplay charge + 1.5s Semi-Auto hold-to-charge state + client-only GPU presentation driver
 *  for M4A1 Legendary "能量加速系统":
 *  - Authoritative 0..100 "聚能" charge stacks (infinite duration, +1 on Full-Auto valid combat hit, +2%/stack semi-auto
 *    discharge damage; cleared on Semi-Auto shot, weapon switch, or death) + replicated fire mode (`bSemiAutoMode`) +
 *    replicated 1.5s hold-to-charge state (`bChargingSemiAuto`) validated authoritatively on Server.
 *  - Pure-cosmetic 1P viewmodel electromagnetic micro-vibration during 1.5s hold (strictly zero ADS aim drift / ballistic
 *    impact: lateral/vertical/pitch/yaw axes damp to exact 0.0 in ADS, keeping only axial pulse & subtle barrel roll).
 *  - 0.50s heavy post-discharge muzzle-jump recoil envelope (1P viewmodel + synchronized 1P camera kick) that defers
 *    empty-magazine reload cleanly until exact t = 0.50s before automatically entering the reload sequence.
 *  - Pooled client-only 3D Discharge Burst VFX (`SM_M4Energy_DischargeBurst`), 3-slot pooled AAA 5-layer 2.0s lingering
 *    electromagnetic trajectory residue (`SM_M4Energy_RailTrail` + `M_M4Energy_RailTrail` + non-shadow impact corona light)
 *    for both 1P and remote 3P peers, plus pitch-ramping charge hum audio; Dedicated Server spawns ZERO components/Tick. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UM4EnergyAcceleratorComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UM4EnergyAcceleratorComponent();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void Configure(const UColdSteelStatusModel* InProfile, bool bWeaponSwitched = false, bool bSemiAutoFromProfile = false);
    void NotifyShot(bool bSemiAutoDischarge = false);
    void NotifyWorldWeaponChanged();
    void HandleOwnerDeath();

    int32 GetChargeStacks() const { return static_cast<int32>(EnergyChargeStacks); }
    bool IsSemiAutoMode() const { return bSemiAutoMode; }
    bool IsChargingSemiAuto() const { return bLocalChargingSemiAuto || bChargingSemiAuto; }
    bool IsLocalOwnerChargingSemiAuto() const { return bLocalChargingSemiAuto; }
    float GetHoldChargeAlpha() const;

    /** Called each tick while LMB is held in Semi-Auto mode on local owner. Returns true ONLY once 1.5s charge completes! */
    bool TickSemiAutoCharge(double Now);
    /** Immediately aborts any in-progress 1.5s hold-to-charge (early release, reload, sprint, weapon switch, V-toggle, death). */
    void CancelSemiAutoCharge();
    /** Server-authoritative validation & consumption of the 1.5s Semi-Auto charge duration inside ServerRememberGenericLaunch. */
    bool ValidateAndConsumeServerCharge(double Now);

    /** Pure cosmetic 1P viewmodel vibration during 1.5s hold; never touches camera, ADS sight line, or shot trajectory. */
    bool EvaluateChargeJitterOffset(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const;

    /** Heavy 0.50s post-discharge muzzle-jump recoil & reload deferral handoff (Semi-Auto Charged Discharge only). */
    void BeginDischargeRecoil(double Now, bool bQueueAutoReload, int32 CapturedStacks = -1);
    void CancelDischargeRecoil();
    bool IsDischargeRecoilActive(double Now) const;
    void QueueAutoReloadAfterRecoil();
    bool ConsumePendingPostRecoilReload(double Now);
    bool EvaluateDischargeRecoilViewmodel(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const;
    bool EvaluateDischargeRecoilCamera(float AdsAlpha, FVector& OutCamLoc, FRotator& OutCamRot) const;

    /** Trigger 3D muzzle discharge burst + flash light (instant locally; optionally multicast to 3P peers on Authority). */
    void TriggerDischargeBurst(int32 CapturedStacks, bool bBroadcastToRemote);

    /** Spawn AAA 5-layer lingering 2.0s electromagnetic railgun trajectory residue (pooled, 1P & remote 3P, zero DS cost). */
    void SpawnRailgunTrail(FVector Start, const FVector& End, float InitialAge, bool bFirstPersonOrigin, int32 CapturedStacks = -1);

    /** Called locally when owner toggles V; immediately updates local mode & notifies server via Reliable RPC. */
    void SetFireModeFromOwner(bool bInSemiAuto);
    UFUNCTION(Server, Reliable) void ServerSetSemiAutoMode(bool bInSemiAuto);
    UFUNCTION(Server, Reliable) void ServerSetSemiAutoCharging(bool bInCharging);
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlayDischargeBurst(uint8 CapturedStacks);

    /** Server/Standalone authoritative +1 stack on Full-Auto hit (capped at MaxChargeStacks = 80). */
    void AddChargeStackAuthority();
    /** Server/Standalone authoritative snapshot & clear when firing Semi-Auto full-mag discharge (arms 50% miss retention). */
    int32 ConsumeStacksForSemiAutoShot(uint32 FireSequence);
    /** Server/Standalone authoritative confirmation that the Semi-Auto shot struck an enemy (consumes 100% of stacks). */
    void NotifySemiAutoShotHitEnemy(uint32 FireSequence);
    /** Client-side optimistic visual clear on Semi-Auto fire (reconciled immediately by server replication). */
    void PredictSemiAutoDischargeClient();
    /** Server/Standalone authoritative reset (weapon switch / unequip / death). */
    void ResetChargeStacksAuthority();

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    static constexpr int32 MaxRailTrailSlots = 3;

    UFUNCTION() void OnRep_ChargeState();
    UFUNCTION() void OnRep_ChargingSemiAuto();
    void WakePresentationTick();
    void RefreshCachedWorldMeshes();
    void PushParametersToMesh(USkeletalMeshComponent* Mesh, FM4EnergyMeshMIDSet& Cache, float Surge, float ChargeAlpha, float SemiReady, float HoldCharge, float AdsDim);
    void PushParametersToMagazine(UStaticMeshComponent* MagComp, float Surge, float ChargeAlpha, float SemiReady, float HoldCharge);
    void EnsureDischargeVFXComponents(class AFPSGAMECharacter* Char);
    void StartLocalDischargeBurstVisual(int32 CapturedStacks);
    void UpdateDischargeVFXAndLight(class AFPSGAMECharacter* Char, float DeltaTime, float HoldCharge, float AdsAlpha);
    void UpdateChargeStageAudio(class AFPSGAMECharacter* Char, float HoldCharge, const FVector& MuzzleLoc, bool bHaveMuzzle);
    void UpdateRailTrails(float DeltaTime, float AdsAlpha);
    void HideAllRailTrails();
    bool HasActiveRailTrails() const;
    void StopChargeStageAudio(float FadeOutSec = 0.06f);
    void HideTransientVFX();
    bool HasActiveVisualTarget() const;
    void ResolveSemiAutoMissTimeout();
    void ClearPendingSemiAutoMissCheck();

    UPROPERTY(ReplicatedUsing=OnRep_ChargeState)
    uint8 EnergyChargeStacks = 0;

    UPROPERTY(ReplicatedUsing=OnRep_ChargeState)
    bool bSemiAutoMode = false;

    UPROPERTY(ReplicatedUsing=OnRep_ChargingSemiAuto)
    bool bChargingSemiAuto = false;

    // Server-authoritative charge start timestamp & 50% miss-retention ledger (zero DS Tick!)
    double ServerChargeStartTime = -1.0;
    bool bPendingSemiShotCheck = false;
    uint32 PendingSemiShotSeq = 0;
    int32 PendingSemiShotCapturedStacks = 0;
    bool bPendingSemiShotHitEnemy = false;
    uint32 LastRefundedSemiShotSeq = 0;
    int32 LastRefundedSemiShotStacks = 0;
    FTimerHandle SemiAutoMissTimer;

    // Local owner hold-to-charge state (1.5s)
    bool bLocalChargingSemiAuto = false;
    double LocalChargeStartTime = -1.0;
    float LocalHoldChargeAlpha = 0.f;

    // Local owner 0.50s heavy post-discharge recoil + auto-reload deferral state
    bool bDischargeRecoilActive = false;
    double DischargeRecoilStartTime = -1.0;
    bool bPendingPostRecoilReload = false;
    float DischargeRecoilChargeScale = 0.f;

    // Remote 3P visual charge ramp stamp (client-only)
    double RemoteChargeStartClientTime = -1.0;

    // Discharge burst VFX animation state (client-only)
    bool bDischargeBurstActive = false;
    float DischargeBurstElapsed = 0.f;
    float DischargeBurstChargeScale = 0.f;
    float MuzzleFlashLightAlpha = 0.f;

    float EnergySurge = 0.f;
    bool bWorldMeshesDirty = true;
    bool bLocalEquipped = false;
    bool bBodyEquipped = false;
    bool bNeedsVisualPush = false;
    float NextWorldMeshScanTime = 0.f;

    UPROPERTY(Transient) FM4EnergyMeshMIDSet FirstPersonMIDs;
    UPROPERTY(Transient) TArray<FM4EnergyMeshMIDSet> ThirdPersonMIDs;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> CachedWorldMeshes;

    TWeakObjectPtr<UStaticMeshComponent> CachedMagComp;
    TWeakObjectPtr<class UFPSPlayerBodyComponent> CachedBody;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MagBarMID;
    float LastMagSurge = -1.f;
    float LastMagCharge = -1.f;
    float LastMagSemi = -1.f;
    float LastMagHold = -1.f;

    // Pooled client-only VFX & 3-stage charge audio (strictly nullptr/empty on Dedicated Server)
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> DischargeBurstComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DischargeBurstMID;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ChargeMuzzleLight;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ChargeStageAudio[3];
    uint8 ChargeAudioStagePlayed = 0;
    bool bChargeAudioWasLocal = false;
    UPROPERTY(Transient) TArray<FM4EnergyRailTrailSlot> RailTrailPool;
};
