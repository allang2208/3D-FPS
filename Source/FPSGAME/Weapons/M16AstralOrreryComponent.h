#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "M16AstralOrreryComponent.generated.h"

class AFPSGAMECharacter;
class UAnimSequence;
class UAudioComponent;
class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USceneComponent;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FM16AstralRingRig
{
    GENERATED_BODY()

    TWeakObjectPtr<USkeletalMeshComponent> HostMesh;
    UPROPERTY(Transient) TObjectPtr<USceneComponent> CoreAssemblyRoot;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> OrbCore;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Ring1InnerGold;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Ring2MidPlatinum;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Ring3OuterHalo;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> TrailInner;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> TrailMid;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> CoreVentPlume;

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> OrbCoreMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> TrailInnerMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> TrailMidMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CoreVentPlumeMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> StarCoreMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WaveguideMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BarrelMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ChassisMID;

    bool bIsFirstPerson = false;
    bool bCoreDetachedToHand = false;
    bool bStaticCoreHidden = false;
    int32 StaticCoreSlotIndex = INDEX_NONE;
    float LastOverdrive = -1.f;
    float LastCharge = -1.f;
    float LastFlicker = -1.f;
    float LastSpent = -1.f;
    float LastAdsDim = -1.f;

    bool IsValidFor(const USkeletalMeshComponent* Mesh) const;
    void RestoreStaticCoreVisibility();
    void DestroyAll();
};

USTRUCT()
struct FM16AstralPlasmaBlastSlot
{
    GENERATED_BODY()

    UPROPERTY(Transient) TObjectPtr<USceneComponent> Root;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BeamMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BeamMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> CoreMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CoreMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> DomeMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DomeMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> RingMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> RingMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ArcsMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ArcsMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ScorchMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ScorchMID;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ExplosionNiagara;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> FlashLight;

    FVector BlastOrigin = FVector::ZeroVector;
    FVector BlastNormal = FVector::UpVector;
    float BlastYawDeg = 0.f;
    bool bActive = false;
    bool bHasBlast = false;
    bool bFirstPersonOrigin = false;
    float Age = 0.f;
    float BeamLengthM = 12.f;

    void HideAll();
    void DestroyAll();
};

/** Replicated gameplay + 3A GPU VFX/Audio/CoreSwap controller for M16A2 Legendary Body
 *  "星陨仪轨 · 精密星图枪身系统" (m16a2_astral_orrery_system):
 *
 *  - Tap LMB (<0.22s): Standard 5-round Quincunx Volley (0..50m zero spread).
 *  - Hold LMB (>=0.14s gate -> 1.50s charge, NO fire-mode switch, ZERO ammo consumed, works even at 0 mag):
 *      * Gyro rings accelerate 1x -> 15.5x with fierce strobe flickering on core, waveguide & square barrel.
 *      * Dedicated 3-stage cosmic-energy charge audio (1P Stereo + 3P Spatial Mono _3D).
 *      * Discharges blazing sapphire plasma cannon ray (220m); hitting ANY enemy OR hard surface detonates
 *        a 7-layer 3A Blue Plasma Energy Explosion (3.8m radius) dealing high INT (primary) + WIS (secondary)
 *        magic damage with full server authority & multiplayer replication.
 *      * Heavy M4-style upward muzzle-jump recoil (0.46s) hands off seamlessly into custom 60fps CoreSwap
 *        animation (`A_M16_Astral_CoreSwap`) where the left hand physically plucks out the spent overheated
 *        Orb Core + ALL 3 Concentric Gyro Rings from the open diamond cavity (venting cooling plasma wisps)
 *        and snaps in a fresh luminous sapphire core + rings.
 *  - Dedicated Server Safe: ZERO VFX meshes, ZERO MIDs, ZERO audio components, ZERO TickComponent on DS. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UM16AstralOrreryComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UM16AstralOrreryComponent();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void BeginPlay() override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

    /** Sync authoritative & client state whenever active profile / weapon changes. */
    void Configure(const UColdSteelStatusModel* InProfile, bool bWeaponSwitched = false);

    /** Refresh 1P viewmodel and 3P world weapon ring rigs after weapon swap or body mod change. */
    void NotifyWorldWeaponChanged();

    /** Spike rotational speed & emissive overdrive on local 1P or remote 3P volley fire. */
    void NotifyShot();

    /** Cleanly abort charge, recoil, and CoreSwap on owner death. */
    void HandleOwnerDeath();

    /** Count carried 「星陨核心」 (astral_orrery_core) in player backpack/compartment (Place 0 & Place 5 only; excludes home warehouse). */
    static int64 CountCarriedAstralCores(const UColdSteelStatusModel* Model);

    // ── Hold-to-Charge State Machine (NO Fire-Mode Switch) ──
    void BeginTriggerHold(double Now);
    /** Called on physical LMB release (`FireInputReleased`). Returns true if release was a quick tap (<0.22s) that should fire the 5-round Quincunx Volley! */
    bool HandleTriggerRelease(double Now);
    /** Called every frame while LMB is held (`ServiceHeldFire`). Returns true ONLY on the exact frame 1.50s charge completes! */
    bool TickHoldCharge(double Now);
    /** Immediately cancels any pending trigger hold or in-progress plasma charge (early release, sprint, switch, cast, death). */
    void CancelHoldCharge();
    /** Immediately cancels hold, charge, discharge recoil, and active CoreSwap (priority interrupt / weapon switch / death). */
    void CancelAllActions();

    bool IsTriggerHoldPending() const { return bTriggerHoldPending; }
    bool IsLocalOwnerChargingPlasma() const { return bLocalChargingPlasma; }
    bool IsLocalOwnerHoldingOrCharging() const { return bTriggerHoldPending || bLocalChargingPlasma; }
    bool IsChargingPlasma() const { return bLocalChargingPlasma || bChargingPlasma; }
    float GetHoldChargeAlpha() const;

    // ── Empowered Discharge Execution & Heavy Upward Recoil -> CoreSwap Handoff ──
    /** Execute zero-ammo 1.5s empowered plasma discharge (local instant presentation + authoritative Server RPC). */
    void ExecuteEmpoweredDischarge(AFPSGAMECharacter* Shooter);
    void BeginDischargeRecoil(double Now);
    void CancelDischargeRecoil();
    bool IsDischargeRecoilActive(double Now) const;
    /** Returns true once the 0.46s heavy upward recoil completes and the weapon should launch `A_M16_Astral_CoreSwap`. */
    bool ConsumePendingCoreSwap(double Now);

    /** Begin local 1P CoreSwap state; returns AnimSequence + duration for `AFPSGAMECharacter` to play under `EAKMWeaponState::Inspecting`. */
    bool StartCoreSwapLocal(UAnimSequence*& OutClip, float& OutDuration);
    /** Called from `FinishWeaponAction()` / interrupt to guarantee CoreAssemblyRoot is re-seated on WPN_root. */
    void FinishCoreSwapLocal();
    bool IsCoreSwapActive() const { return bLocalCoreSwapActive; }
    bool IsBusyOrSwapping(double Now) const { return bLocalCoreSwapActive || IsDischargeRecoilActive(Now); }

    /** Pure cosmetic 1P viewmodel electromagnetic vibration during 1.5s hold (zero ADS sightline drift). */
    bool EvaluateChargeJitterOffset(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const;
    /** Heavy 0.46s post-discharge skyward muzzle-jump viewmodel offset + subtle CoreSwap seat kick. */
    bool EvaluateDischargeRecoilViewmodel(float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const;
    /** Synchronized 0.46s heavy post-discharge camera kick. */
    bool EvaluateDischargeRecoilCamera(float AdsAlpha, FVector& OutCamLoc, FRotator& OutCamRot) const;
    /** CoD MW19/MWII-grade rigid GripPivot viewmodel shake during CoreSwap (unlatch pull + forceful palm-slap + ignition). */
    bool EvaluateCoreSwapViewmodel(float ElapsedSec, float AdsAlpha, FVector& OutLocOffset, FQuat& OutRotOffset) const;
    /** CoD MW19/MWII-grade direct camera location/rotation/FOV shake during CoreSwap (mirrors M4/HK416 empty-reload bolt slap). */
    bool EvaluateCoreSwapCamera(float ElapsedSec, float AdsAlpha, FVector& OutCamLoc, FRotator& OutCamRot, float& OutCamFOV) const;

    /** Attach/pose (or clean up) rings on non-ticking standalone previews, pickups, and icon studio rigs. */
    void SyncPreviewRings(bool bVisible, float PhaseSeconds = 0.f);
    /** Advance preview ring rotation smoothly inside the Gunsmith / Artisan Refit 3D workbench. */
    void AdvancePreviewSpin(float DeltaTime);

    // ── Multiplayer RPCs ──
    UFUNCTION(Server, Reliable)
    void ServerSetAstralCharging(bool bInCharging);

    UFUNCTION(Server, Reliable)
    void ServerFireAstralPlasma(FVector_NetQuantize AimOrigin, FVector_NetQuantizeNormal AimDir, FVector_NetQuantize MuzzleOrigin);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastAstralPlasmaDischarge(
        FVector_NetQuantize BeamStart,
        FVector_NetQuantize ImpactPoint,
        FVector_NetQuantizeNormal ImpactNormal,
        bool bHitSomething,
        bool bHitHardSurface);

private:
    static constexpr int32 MaxPlasmaBlastSlots = 3;

    UFUNCTION() void OnRep_ChargingPlasma();

    bool ShouldRunPresentation() const;
    bool IsEquippedOnAuthority() const;
    const UColdSteelStatusModel* ResolveModel() const;
    void WakePresentationTick();

    void EnsureRingAssetsLoaded();
    void EnsureVFXAndAudioLoaded();
    void EnsureRigBuilt(FM16AstralRingRig& Rig, USkeletalMeshComponent* Host, bool bFirstPerson);
    void ApplyRigPresentation(
        FM16AstralRingRig& Rig,
        float Phase,
        float Overdrive,
        float ChargeAlpha,
        float Flicker,
        float CoreSpent,
        float VentAlpha,
        float AdsDim,
        bool bStallRings,
        bool bHideCoreDuringSwap);
    void RefreshWorldWeaponRigs();
    void DestroyAllRigs();

    // Charge audio, muzzle corona & plasma beam/blast VFX (client-only, strictly skipped on DS)
    void EnsureMuzzleVFXComponents(AFPSGAMECharacter* Char);
    void UpdateMuzzleChargeVFXAndLight(AFPSGAMECharacter* Char, float DeltaTime, float ChargeAlpha, float Flicker, float AdsAlpha);
    void UpdateChargeStageAudio(AFPSGAMECharacter* Char, float ChargeAlpha, const FVector& MuzzleLoc, bool bHaveMuzzle);
    void StopChargeStageAudio(float FadeOutSec = 0.06f);
    void HideTransientVFX();

    void SpawnPlasmaBeamAndExplosionClient(
        FVector BeamStart,
        const FVector& ImpactPoint,
        const FVector& ImpactNormal,
        bool bHasBlast,
        bool bHitHardSurface,
        bool bFirstPersonOrigin);
    void UpdatePlasmaBlasts(float DeltaTime, float AdsAlpha);
    bool HasActivePlasmaBlasts() const;
    void DestroyAllPlasmaBlasts();

    // Local 1P & remote 3P CoreSwap orchestration
    void UpdateLocalCoreSwap(AFPSGAMECharacter* Char, float DeltaTime);
    void UpdateRemoteCoreSwap(AFPSGAMECharacter* Char, float DeltaTime);
    void AttachCoreToHand(FM16AstralRingRig& Rig, bool bSnapToReceiptOffset);
    void AttachCoreToWeapon(FM16AstralRingRig& Rig);
    void PlayCoreSwapCue(AFPSGAMECharacter* Char, USoundBase* Sound1P, USoundBase* Sound3D, bool bLocal, float Vol1P, float Vol3D);

    // Server-authoritative raycast + high INT (primary) / WIS (secondary) magic blast detonation
    bool HasCoreAvailableForDischarge(const AFPSGAMECharacter* Shooter, const UColdSteelStatusModel* Model) const;
    bool ConsumeCarriedAstralCoreAuthority(AFPSGAMECharacter* Shooter, UColdSteelStatusModel* AuthorityModel);
    void NotifyMissingAstralCoreLocal(AFPSGAMECharacter* Char, double Now);
    void ResolveAstralPlasmaAuthority(
        AFPSGAMECharacter* Shooter,
        const FVector& AimOrigin,
        const FVector& AimDir,
        const FVector& MuzzleOrigin);

    // ── Replicated state ──
    UPROPERTY(ReplicatedUsing=OnRep_ChargingPlasma)
    bool bChargingPlasma = false;

    // ── Authority-only anti-cheat ledger (ZERO DS Tick) ──
    bool bBodyEquipped = false;
    double ServerChargeStartTime = -1.0;
    double ServerLastDischargeTime = -10.0;
    TWeakObjectPtr<const UColdSteelStatusModel> Profile;

    // ── Local owner Hold-to-Charge state ──
    bool bTriggerHoldPending = false;
    double TriggerHoldPressTime = -1.0;
    bool bPlasmaDischargedThisHold = false;
    bool bLocalChargingPlasma = false;
    double LocalChargeStartTime = -1.0;
    float LocalHoldChargeAlpha = 0.f;
    double LastMissingCoreNoticeTime = -10.0;

    // ── Local owner 0.46s Heavy Upward Recoil -> CoreSwap Handoff ──
    bool bDischargeRecoilActive = false;
    double DischargeRecoilStartTime = -1.0;
    bool bPendingCoreSwapAfterRecoil = false;

    // ── Local 1P CoreSwap state ──
    bool bLocalCoreSwapActive = false;
    float LocalCoreSwapElapsed = 0.f;
    float LocalCoreSwapDuration = 2.00f;
    uint8 LocalCoreSwapStage = 0; // 0=reaching, 1=detached/spent, 2=swapped/fresh, 3=seated, 4=ignited
    bool bLocalCoreInsertAudioPlayed = false;
    float CoreSeatKickAlpha = 0.f;
    float CoreIgniteSurgeAlpha = 0.f;

    // ── Remote 3P visual tracking (client-only) ──
    double RemoteChargeStartClientTime = -1.0;
    bool bRemoteCoreSwapActive = false;
    float RemoteCoreSwapElapsed = 0.f;
    uint8 RemoteCoreSwapStage = 0;
    bool bRemoteCoreInsertAudioPlayed = false;

    // ── Muzzle burst & flash light transient state (client-only) ──
    bool bMuzzleBurstActive = false;
    float MuzzleBurstElapsed = 0.f;
    float MuzzleFlashLightAlpha = 0.f;

    // ── Cached assets (client-only) ──
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> OrbCoreMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> Ring1Mesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> Ring2Mesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> Ring3Mesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> TrailInnerMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> TrailMidMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> CoreVentPlumeMesh;
    bool bRingAssetsAttempted = false;

    UPROPERTY(Transient) TObjectPtr<UStaticMesh> PlasmaBeamMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MuzzleChargeMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> BlastCoreMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> BlastDomeMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> BlastRingMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> BlastArcsMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> BlastScorchMesh;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> PlasmaExplosionNiagara;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> CoreSwapAnim;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> PlasmaAttenuation;
    UPROPERTY(Transient) TObjectPtr<USoundConcurrency> PlasmaConcurrency;
    bool bVfxAudioAssetsAttempted = false;

    // ── Weapon Rigs & Pooled Transient VFX/Audio ──
    UPROPERTY(Transient) FM16AstralRingRig FirstPersonRig;
    UPROPERTY(Transient) TArray<FM16AstralRingRig> WorldWeaponRigs;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> MuzzleChargeComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MuzzleChargeMID;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ChargeMuzzleLight;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ChargeStageAudio[3];
    uint8 ChargeAudioStagePlayed = 0;
    bool bChargeAudioWasLocal = false;
    UPROPERTY(Transient) TArray<FM16AstralPlasmaBlastSlot> PlasmaBlastPool;

    float SpinPhaseSeconds = 0.f;
    float OverdriveAlpha = 0.f;
};
