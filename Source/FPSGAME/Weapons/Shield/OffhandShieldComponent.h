#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "../../Skills/ShieldSlamTypes.h"
#include "../../Skills/ShieldChargeTypes.h"
#include "../../Skills/ShieldThrowTypes.h"
#include "OffhandShieldPistolBrace.h"
#include "OffhandShieldComponent.generated.h"

class UAnimSequence;
class UCameraComponent;
class UColdSteelStatusModel;
class UKukriArmsMeshComponent;
class ULineBatchComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class USoundBase;
class UFPSFootstepAudioComponent;
class AFPSGAMECharacter;
class AAvengerShieldProjectile;
struct FShieldSlamCast;
struct FShieldChargeCast;
struct FShieldThrowCast;
struct FStreamableHandle;

/**
 * First-person offhand Shield controller (left-hand-only shared SK_FrostSword_Arms rig + SM_WoodenBuckler).
 *
 * Supports:
 * - Lone offhand shield (with bare right fist), one-handed melee + shield, staff + shield, torch + shield, pistol + shield.
 * - Full authored 120 fps motion set: Equip, Idle (with subtle locomotion carry sway), AttackYield
 *   (smooth main-hand attack avoidance clearing Kukri/Hatchet/Staff/Unarmed/Pistol swings),
 *   and UMeleeGuardComponent-driven Guard / GuardHit / GuardBreak.
 * - Seamless modular outfit support (PreloadModularOutfit), offhand reload handoff (pistol), and consumable stow.
 */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UOffhandShieldComponent : public UActorComponent
{
    GENERATED_BODY()
    friend class UPlayerKnockdown1PAuditCommandlet;
public:
    UOffhandShieldComponent();

    static UOffhandShieldComponent* Find(const AActor* Owner);
    static bool IsEquippedOn(const AActor* Owner);
    static bool PresentsLeftHand(const AActor* Owner);

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Tick) override;

    void RefreshEquipment(UColdSteelStatusModel* Profile = nullptr);

    bool IsEquipped() const { return bEquipped; }
    bool CanOperateLeftHand() const;
    bool OwnsLeftHand() const;
    bool IsEquipping() const { return bEquipping; }
    bool IsAttackYielding() const { return bAttackYielding; }
    bool IsGuardActive() const;
    bool IsQuickCombatActive() const;
    bool BeginQuickCombat();
    bool IsShieldSlamActive() const { return bSlamActive; }
    bool IsShieldSlamBracing() const;
    float GetShieldSlamCastDamageReduction() const;
    bool BeginShieldSlam();
    void CancelShieldSlam();
    FString ShieldSlamStatusText() const;
    void GetShieldSlamCameraMotion(FVector& OutLoc, FRotator& OutRot, float& OutFOV) const;
    void NotifyShieldSlamServerHits(int32 HitCount);
    /** Authoritative 120-156 deg frontal fan AOE execution (+ Core A Gale Blast & Path 1-3 specs). */
    static int32 ExecuteAuthoritativeShieldSlamFan(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
        const FVector& Origin, const FVector& Forward, const FShieldSlamCast& Cast, int32& OutKills, bool bPlayLocalFX);
    /** Authoritative Core B (铁壁反杀) delayed 0.28s 360-deg 4.2m Bastion Aftershock + full Aegis top-up. */
    static int32 ExecuteAuthoritativeShieldSlamAftershock(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
        const FVector& Origin, const FShieldSlamCast& Cast, int32& OutKills, bool bPlayLocalFX);
    /** Authoritative Core B (铁壁反杀) automatic 3.2m retaliatory wave triggered on perfect shield parry. */
    static int32 ExecuteAuthoritativeShieldSlamParryWave(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
        const FVector& Origin, const FVector& Forward, const FShieldSlamCast& Cast, bool bPlayLocalFX);
    /** Authoritative shield block / perfect parry hook for Path 2 Col 1 (招架瞬扫) & Core B (铁壁反杀). */
    static void HandleAuthoritativeShieldGuardEvent(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
        bool bParried, AActor* Attacker);
    bool IsShieldChargeActive() const { return bChargeActive; }
    bool IsShieldChargeMovementLocked() const;
    bool IsShieldChargeBracing() const;
    float GetShieldChargeDamageReduction() const;
    float GetShieldChargeGuardHalfAngleDegrees() const;
    bool IsShieldChargeSlowImmune() const;
    void NotifyShieldChargeBlockedHit(bool bFullImmune);
    void HandleAuthoritativeShieldChargeBlock(const AActor* Attacker);
    FVector GetShieldChargeDirection() const { return ChargeDirection; }
    bool BeginShieldCharge();
    void CancelShieldCharge();
    FString ShieldChargeStatusText() const;
    void GetShieldChargeCameraMotion(FVector& OutLoc, FRotator& OutRot, float& OutFOV) const;
    void NotifyShieldChargeServerResult(bool bAccepted, bool bArrested, int32 HitCount, const FVector& CuePos);
    /** True if hitting Target must arrest Shield Charge (Boss/Lord or immovable/anchored/control-immune monster). */
    static bool IsShieldChargeArrestTarget(const AActor* Target);
    /** Traces head-on solid walls / VillageDefense masonry while ignoring carried & bystander monster meshes in front of the shield. */
    static bool TraceShieldChargeSolidWall(UWorld* World, const AFPSGAMECharacter* Pawn,
        const FVector& TraceStart, const FVector& Dir, float TraceDistCM, FHitResult& OutWallHit);
    /** Authoritative Core A (撼地终结) single-tick carry step dragging captured targets in a compact frontal fan. */
    static int32 AdvanceAuthoritativeShieldChargeCarry(AFPSGAMECharacter* Pawn, const FVector& ChargeDir,
        TArray<TWeakObjectPtr<AActor>>& CarriedTargets, float Delta, float NormalDownSeconds, float ArrestDownSeconds);
    /** Authoritative Core A (撼地终结) terminal release forcing knockdown on all carried targets. */
    static int32 ReleaseAuthoritativeShieldChargeCarry(AFPSGAMECharacter* Pawn, const FVector& ChargeDir,
        TArray<TWeakObjectPtr<AActor>>& CarriedTargets, float DownSeconds, bool bArrestSlam, bool bCancelled = false);
    /** Authoritative single-target Shield Charge ram contact shared by standalone/host and remote server RPC. */
    static bool ExecuteAuthoritativeShieldChargeContact(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
        AActor* Target, const FVector& Origin, const FVector& ChargeDir, const FShieldChargeCast& Cast,
        bool& OutKilled, bool& OutBossArrest, bool bPlayLocalFX, int32 CounterStacks = 0,
        TArray<TWeakObjectPtr<AActor>>* InOutCarriedTargets = nullptr);
    /** Authoritative Core A (撼地终结) 360-deg Earthshatter shockwave on arrest/brake. */
    static int32 ExecuteAuthoritativeShieldChargeEarthshatter(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
        const FVector& Origin, const FShieldChargeCast& Cast, bool bArrestUpgraded, int32 CounterStacks,
        int32& OutKills, bool bPlayLocalFX, const TArray<TWeakObjectPtr<AActor>>* CarriedTargets = nullptr);
    /** Authoritative Path 2 Col 1 (逆势蓄震) radial weakness shockwave + stamina refund on frontal block. */
    static void ExecuteAuthoritativeShieldChargeCounterShock(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
        const FVector& Origin, const FShieldChargeCast& Cast, bool bPlayLocalFX);

    // Avenger's Shield / 复仇飞盾 (shieldThrow) state machine & projectile handoff
    bool IsShieldThrowActive() const { return ThrowPhase != EShieldThrowPhase::Inactive; }
    bool IsShieldAbsentFromHand() const;
    bool IsThrowAimPreviewActive() const { return bThrowAimPreview; }
    void SetThrowAimPreview(bool bActive);
    void ReleaseThrowAimPreview();
    bool BeginShieldThrow();
    void CancelShieldThrow(bool bDestroyProjectile = true);
    FString ShieldThrowStatusText() const;
    void GetShieldThrowCameraMotion(FVector& OutLoc, FRotator& OutRot, float& OutFOV) const;
    void GetShieldHandoffCameraMotion(FVector& OutLoc, FRotator& OutRot) const;
    bool EvaluatePistolReloadAccent(FVector& OutOffset, FRotator& OutRot) const;
    bool GetShieldThrowCatchWorldTransform(FTransform& OutTransform) const;
    void NotifyShieldThrowRemoteImpact(float Strength = 1.f);
    void BeginShieldThrowCatchFromProjectile(AAvengerShieldProjectile* Projectile);
    void NotifyShieldThrowProjectileReturned(AAvengerShieldProjectile* Projectile, int32 HitCount, int32 KillCount);
    void NotifyShieldThrowServerResult(bool bAccepted);
    void HandleShieldThrowServerEvent(uint8 EventKind, const FVector& WorldPos, int32 HitCount, int32 KillCount);

    void AdvanceActionBeforeCamera(float Delta);
    bool GetQuickCombatStrikeProbe(FVector& Origin);
    /** Main-hand weapon clearance during ShieldBash / ShieldSlam (with smooth cancel-return blending). */
    bool HasMainHandBashClearance() const;
    bool EvaluateKukriBashClearance(FTransform& OutTransform) const;
    bool GetStaffBashClearance(FVector& OutOffset, FQuat& OutRotation) const;
    bool EvaluatePistolBashClearance(float WeaponADSFactor, FVector& InOutLocation, FQuat& InOutRotation) const;
    bool GetSpellbookBashClearance(FVector& OutOffset, FQuat& OutRotation, FVector& OutPivot) const;
    bool GetUnarmedBashClearance(FVector& OutOffset, FQuat& OutRotation, FVector& OutPivot) const;
    /** Sample body-native 3P pose state (0=Carry, 1=Equip, 2=Yield, 3=Guard, 4=GuardHit, 5=GuardBreak, 6=Bash, 7=Slam, 8=Charge, 9=PistolBraceADS). */
    void SampleBodyShieldState(uint8& OutPose, float& OutProgress) const;
    FName CurrentClipName() const { return CurrentClip; }
    float CurrentClipElapsed() const { return Elapsed; }
    const FString& ShieldInstanceId() const { return ShieldInstance; }

    USkeletalMeshComponent* ArmsMesh() const;
    UStaticMeshComponent* StaticShieldMesh() const { return ShieldMesh; }

    /** Paired 1P pistol+shield single-hand hipfire & perpendicular ADS framing weight (0..1). */
    float PistolFramingWeight() const;
    /** Paired 1P pistol+shield anatomical arm solvers invoked during FinalizeBoneTransform. */
    void ApplyPistolLeftArm(USkeletalMeshComponent& ShieldArms, const TArray<int32>& LeftChain, TArray<FTransform>& Pose);
    void ApplyPistolRightArm(USkeletalMeshComponent& Gun, TArray<FTransform>& Pose);

    // Guard presentation interface invoked by UMeleeGuardComponent for Shield, KukriShield & PistolShield hosts.
    FName GuardClipForHost(bool bPistolShield, bool bHit = false) const;
    bool CanPresentGuard() const;
    bool CanUseGuardPresentation() const;
    bool CanQueueGuard() const;
    bool CanStartGuard() const;
    void PrepareGuard();
    const UAnimSequence* GuardAnimation(FName Clip) const;
    float GuardClipLength(FName Clip, float Fallback) const;
    void CaptureGuardBlend(float Seconds);
    void EnterGuardPresentation(FName Clip, float Age, bool bBreak = false);
    void SampleGuardPresentation(FName Clip, float Age);
    void ExitGuardPresentation(float BlendSeconds = -1.f);

private:
    void InitializeLocalPresentation();
    void ApplyLoadedAssets();
    void UpdateVisibility();
    void SetClip(FName Name, bool bLoop, float BlendSeconds = 0.f);
    void SamplePose(float Time);
    void SyncShieldTransform();
    bool ShouldYieldForMainHandAttack() const;
    void AdvanceEquipOrLocomotion(float Delta);
    void AdvanceShieldSlam(float Delta);
    void TriggerShieldSlamContact();
    void PlayShieldSlamAudio(bool bImpact, const FVector& CuePos, bool bWorldOnly = false, int32 HitCount = 1) const;
    void AdvanceShieldCharge(float Delta);
    void AdvanceShieldChargePendingEarthshatter(float Delta);
    void FinishShieldCharge(bool bCancelled);
    void PlayShieldChargeAudio(uint8 CueKind, const FVector& CuePos, int32 HitCount = 1) const;
    void AdvanceShieldThrow(float Delta);
    bool CanStartThrowAimPreview(bool bPostNotices) const;
    void RefreshThrowAimPreview();
    void LaunchShieldThrowProjectile();
    void PlayShieldThrowAudio(uint8 CueKind, const FVector& CuePos) const;
    void UpdatePistolBraceKinematics(float Delta, const AFPSGAMECharacter* Pawn, bool bPistolIdleRelax, bool bBracedActive, bool bGuardReactingNow);
    void CachePistolRightGun(USkeletalMeshComponent& Gun);
    float EvaluateLiveGuardClearanceWeight() const;
    bool SampleBaseBashClearance(FVector& OutOffset, FVector& OutAngles) const;

    UPROPERTY(Transient) TObjectPtr<UKukriArmsMeshComponent> Arms;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ShieldMesh;
    UPROPERTY(Transient) TMap<FName, TObjectPtr<UAnimSequence>> Animations;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> CurrentAnimation;

    TWeakObjectPtr<UCameraComponent> Camera;
    TWeakObjectPtr<UColdSteelStatusModel> Model;
    TWeakObjectPtr<UFPSFootstepAudioComponent> Footsteps;
    TSharedPtr<FStreamableHandle> AssetLoad;
    FDelegateHandle EquipmentChanged;

    bool bEquipped = false;
    bool bAssetsReady = false;
    bool bEquipmentResolved = false;
    bool bEquipping = false;
    bool bAttackYielding = false;
    bool bWasPresenting = false;
    bool bGuardPresentation = false;
    bool bSlamActive = false;
    bool bSlamSweepFXDone = false;
    bool bSlamContactDone = false;
    bool bSlamUsedClientRPC = false;
    bool bChargeActive = false;
    bool bChargeUsedClientRPC = false;
    bool bChargePrepFXDone = false;
    bool bChargeRushStarted = false;
    bool bChargeDepenetrated = false;
    bool bChargeArrested = false;
    bool bChargeArrestImpact = false;
    bool bChargeClientBrakeSent = false;
    bool bCachedNotchedRim = false;
    float CachedGuardRaiseSpeedMul = 1.f;
    float CachedOffhandReloadLowerSpeedMul = 1.f;
    int32 ChargeWakeSlot = INDEX_NONE;
    uint8 LastClearanceKind = 0; // 0=None, 1=Bash, 2=Slam, 3=Charge

    FString ShieldInstance;
    FString ShieldMeshPath;
    FString ShieldVisualKey;
    FName CurrentClip = NAME_None;
    float Elapsed = 0.f;
    int32 SlamFanSlot = INDEX_NONE;
    float SlamAge = 0.f;
    float SlamImpactAge = -1.f;
    float SlamImpactStrength = 0.f;
    float SlamHitStopRemaining = 0.f;
    float SlamHitStopDuration = 0.f;
    float SlamMissApexAge = -1.f;
    FShieldSlamCast SlamCastSnapshot;
    bool bSlamAftershockPending = false;
    float SlamAftershockRemaining = 0.f;
    FVector SlamAftershockOrigin = FVector::ZeroVector;
    void AdvanceShieldSlamAftershock(float Delta);
    uint32 ChargeSerial = 0;
    float ChargeAge = 0.f;
    float ChargeDistanceTarget = 600.f;
    float ChargeDistanceMoved = 0.f;
    float ChargeHitWidthCM = 115.f;
    float ChargeDamageReduction = 0.35f;
    float ChargeGuardHalfAngleDegrees = 70.f;
    bool bChargeSlowImmune = false;
    bool bChargeEarthshatterFired = false;
    bool bChargePendingAirEarthshatter = false;
    float ChargeAirEarthshatterRemaining = 0.f;
    int32 ChargeAirEarthshatterCounterStacks = 0;
    FShieldChargeCast ChargeAirEarthshatterCast;
    bool bChargeMomentumGranted = false;
    int32 ChargeCounterStacks = 0;
    int32 ChargeRefluxUsed = 0;
    FShieldChargeCast ChargeCastSnapshot;
    float ChargeImpactAge = -1.f;
    float ChargeImpactStrength = 0.f;
    float ChargeHitStopRemaining = 0.f;
    float ChargeHitStopDuration = 0.f;
    float ChargeMissBrakeAge = -1.f;
    float ChargeBlockRecoilAge = -1.f;
    int32 ChargeHitCount = 0;
    int32 ChargeKillCount = 0;
    FVector ChargeDirection = FVector::ForwardVector;
    FVector ChargePrevLocation = FVector::ZeroVector;
    TSet<TWeakObjectPtr<AActor>> ChargeHitTargets;
    TArray<TWeakObjectPtr<AActor>> ChargeCarriedTargets;

    enum class EShieldThrowPhase : uint8 { Inactive = 0, Throwing, InFlight, Catching };
    EShieldThrowPhase ThrowPhase = EShieldThrowPhase::Inactive;
    bool bThrowAimPreview = false;
    bool bThrowReleased = false;
    bool bThrowUsedClientRPC = false;
    bool bThrowCatchSlamAudioDone = false;
    float ThrowAge = 0.f;
    float ThrowFlightElapsed = 0.f;
    float ThrowCatchAge = 0.f;
    float ThrowRemoteImpactAge = -1.f;
    float ThrowRemoteImpactStrength = 0.f;
    FShieldThrowCast ThrowCastSnapshot;
    TWeakObjectPtr<AAvengerShieldProjectile> ActiveThrownShield;
    UPROPERTY(Transient) TObjectPtr<ULineBatchComponent> ThrowAimPreviewLines;

    float SwayBlend = 0.f;
    float GaitPhase = 0.f;
    FVector SmoothedOffset = FVector::ZeroVector;
    uint8 LastReloadHandoffPhase = 0;
    bool bReloadLowerWhooshPlayed = false;
    bool bReloadRaiseBracePlayed = false;
    bool bEquipWhooshPlayed = false;
    bool bEquipBracePlayed = false;
    FVector ReloadCancelStartOffset = FVector::ZeroVector;
    FRotator ReloadCancelStartRot = FRotator::ZeroRotator;
    bool bWasBashClearanceActive = false;
    float BashClearanceProgress = 0.f;
    float BashReturnAge = -1.f;
    FVector BashReturnOffset = FVector::ZeroVector;
    FVector BashReturnAngles = FVector::ZeroVector;
    float GuardClearanceWeight = 0.f;
    float PistolBraceAlpha = 0.f;
    float PistolBraceSettleAge = -1.f;
    float PistolIdleRelaxAlpha = 0.f;
    float PistolRightWeight = 0.f;
    OffhandShieldPistolBrace::FLeftBraceInput LeftBraceIK;
    TWeakObjectPtr<USkeletalMesh> PistolRightGunMesh;
    int32 PistolRightClavicle = INDEX_NONE;
    int32 PistolRightUpper = INDEX_NONE;
    int32 PistolRightLower = INDEX_NONE;
    int32 PistolRightHand = INDEX_NONE;
    int32 PistolRightTwist01 = INDEX_NONE;
    int32 PistolRightTwist02 = INDEX_NONE;
    TArray<int32> PistolRightBones;
    TArray<FTransform> PistolRightReference;
    TArray<FTransform> PistolRightSource;
    TArray<FTransform> PistolRightTarget;
};
