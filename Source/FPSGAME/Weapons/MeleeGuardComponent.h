#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/NetSerialization.h"
#include "GunsmithSystem.h"
#include "MeleeGuardComponent.generated.h"

class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UDamageType;
class AController;
class USoundBase;
struct FColdSteelItem;

/** Active weapon family currently delegating guard authority to UMeleeGuardComponent. */
UENUM()
enum class EMeleeGuardHost : uint8
{
    None,
    TwoHandedSword,
    Warhammer,
    KukriSingle,
    KukriDual,
    KukriShield,
    Shield,
    PistolShield
};

/**
 * Weapon-agnostic melee guard & parry controller shared by two-handed swords,
 * warhammers and one-handed blades (single-right, lone-offhand-left mirror, dual-wield
 * and main-hand blade + off-hand spellbook).
 *
 * Owns authoritative guard intent, network serial validation, bounded RTT parry
 * compensation, front-sector angle checks, damage-type gating, stamina/guard-break
 * resolution, passive notifications and 3D multiplayer clash audio/VFX.
 */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UMeleeGuardComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UMeleeGuardComponent();

    static UMeleeGuardComponent* Find(const AActor* Owner);

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;

    void RefreshEquipment(UColdSteelStatusModel* Profile);

    EMeleeGuardHost Host() const { return ActiveHost; }
    bool IsGuardWeaponEquipped() const { return ActiveHost!=EMeleeGuardHost::None && !ActiveWeaponInstance.IsEmpty(); }
    bool IsSwordGuard() const { return ActiveHost==EMeleeGuardHost::TwoHandedSword; }
    bool IsToolGuard() const { return ActiveHost==EMeleeGuardHost::Warhammer; }
    bool IsKukriGuard() const { return ActiveHost==EMeleeGuardHost::KukriSingle || ActiveHost==EMeleeGuardHost::KukriDual; }
    bool IsShieldGuard() const { return ActiveHost==EMeleeGuardHost::Shield || ActiveHost==EMeleeGuardHost::KukriShield || ActiveHost==EMeleeGuardHost::PistolShield; }
    bool IsPistolShieldGuard() const { return ActiveHost==EMeleeGuardHost::PistolShield; }
    bool IsSingleHandGuard() const { return ActiveHost==EMeleeGuardHost::KukriSingle; }
    bool IsDualKukriGuard() const { return ActiveHost==EMeleeGuardHost::KukriDual; }
    bool HasShieldGuard() const { return IsShieldGuard(); }

    bool IsGuardHeld() const { return bGuardHeld; }
    bool IsGuarding() const { return bGuarding; }
    bool IsReturningGuard() const { return bReturningGuard; }
    bool IsGuardReacting() const { return bGuardReacting; }
    bool IsGuardBreakActive() const { return bGuardBreakPose; }
    bool IsGuardPoseActive() const { return IsGuardWeaponEquipped() && (bGuarding||bReturningGuard||bGuardReacting||bGuardBreakPose); }
    bool IsGuardRequested() const { return IsGuardWeaponEquipped() && (bGuardHeld||IsGuardPoseActive()); }
    bool IsPoseActiveFor(EMeleeGuardHost QueryHost) const { return ActiveHost==QueryHost && IsGuardPoseActive(); }
    bool IsBreakActiveFor(EMeleeGuardHost QueryHost) const { return ActiveHost==QueryHost && bGuardBreakPose; }
    bool IsRequestedFor(EMeleeGuardHost QueryHost) const { return ActiveHost==QueryHost && IsGuardRequested(); }

    const FString& GuardWeaponInstance() const { return ActiveWeaponInstance; }
    float GuardRaiseSeconds() const;
    float PoseTime() const { return GuardPoseTime; }
    float ReactionRate() const { return GuardReactionRate; }
    float LocalHitstopRemaining() const { return GuardHitstopRemaining; }

    /** Effective defensive stat scaling: 0.5x for single-hand blade, 1.0x for dual blades / shield-paired / 2H weapons. */
    float StatScale() const;
    /** Effective block stamina multiplier: 1.5x for single-hand blade, shield multiplier (e.g. 0.6x) when shield-paired, 1.0x otherwise. */
    float BlockStaminaMultiplier() const;
    /** Effective parry window multiplier: shield multiplier (e.g. 1.3x) when shield-paired, 1.0x otherwise. */
    float ParryWindowMultiplier() const;
    /** Effective guard movement speed multiplier (base 0.50 scaled by active shield grip mods, clamped [0.20, 1.00]). */
    float GuardMoveSpeedMultiplier() const;
    /** Effective shield guard raise/lower transition speed multiplier (1.0 when non-shield). */
    float GuardRaiseSpeedMultiplier() const;

    void BeginGuard();
    void ReleaseGuard();
    void ClearGuard();
    void CancelForHost(EMeleeGuardHost TargetHost);
    void PresentGuardBreak();
    void GuardFeedback(bool bParried);

    /** Authoritative damage resolution; returns remaining damage after parry/block/guard-break. */
    float ResolveGuardDamage(float IncomingDamage,const UDamageType* Type,AController* Instigator,AActor* Causer);

    /** Per-host viewmodel advancement driven by each weapon's post-physics / pre-camera tick. */
    bool TickSwordGuard(float Delta);
    bool TickSwordGuardBreak(float Delta);
    void AdvanceToolGuard(float Delta);
    bool GetToolGuardPose(FName& Clip,float& Seconds,float& Age) const;
    bool TickKukriGuard(float Delta);
    bool TickKukriGuardBreak(float Delta);
    bool GetKukriGuardPose(FName& Clip,float& Seconds,float& Age) const;
    bool TickShieldGuard(float Delta);
    bool TickShieldGuardBreak(float Delta);
    bool GetShieldGuardPose(FName& Clip,float& Seconds,float& Age) const;

    /** Shared camera offset/pulse for active guard host (sword, hammer or kukri). */
    bool GetGuardCameraMotion(FVector& Location,FRotator& Rotation) const;

    void TickNetworkGuard();
    void HandleServerGuardIntent(const FString& Weapon,bool Raised,uint32 IntentSerial);
    void ReceiveGuardResult(const FString& Weapon,uint8 Outcome,float StaminaSpent,double ServerAt,uint32 IntentSerial);

    UFUNCTION(Server,Reliable) void ServerSetGuard(const FString& Weapon,bool Raised,uint32 IntentSerial);
    UFUNCTION(Client,Reliable) void ClientGuardResult(const FString& Weapon,uint8 Outcome,float StaminaSpent,double ServerAt,uint32 IntentSerial);
    UFUNCTION(NetMulticast,Unreliable) void MulticastGuardImpactFX(FVector_NetQuantize Point,FVector_NetQuantizeNormal Normal,bool bParried,bool bShieldGuard);
    /**
     * Lightweight unreliable multicast for shield impact & specialization shockwave events
     * (0=BashHit, 1=ChargeImpact, 2=WallBossStop, 3=EarthshatterNormal, 4=EarthshatterUpgraded,
     *  5=GaleBlast, 6=BastionAftershock, 7=ParryRetaliationWave, 8=ChargeCounterShock, 9=ChargeBlockParry).
     */
    static void BroadcastShieldCombatEvent(AActor* InstigatorPawn,uint8 EventKind,const FVector& Origin,
        const FVector& Direction,float Param=1.f,bool bOwnerAlreadyPredicted=true);
    UFUNCTION(NetMulticast,Unreliable) void MulticastShieldCombatEvent(uint8 EventKind,FVector_NetQuantize Origin,
        FVector_NetQuantizeNormal Direction,float Param,bool bOwnerAlreadyPredicted);
    USoundBase* SelectGuardImpactSound(bool bParried,bool bShieldGuard) const;

    // Sync helpers for audit fixtures that adjust timing/serials via URuneSwordComponent shims.
    void ForceAuditGuardStartedAt(double Timestamp) { GuardStartedAt=Timestamp; }
    void ForceAuditNetworkLoweredAt(double Timestamp) { NetworkGuardLoweredAt=Timestamp; }
    void ForceAuditIntentSerial(uint32 Serial) { GuardIntentSerial=Serial; }
    void ForceAuditToolPose(FName Clip,float Age,float PoseSeconds,bool bBreak);
    double GetGuardStartedAt() const { return GuardStartedAt; }
    double GetNetworkGuardLoweredAt() const { return NetworkGuardLoweredAt; }
    uint32 GetServerGuardIntentSerial() const { return ServerGuardIntentSerial; }
    uint32 GetGuardIntentSerial() const { return GuardIntentSerial; }

private:
    friend class URuneSwordComponent;

    bool CanStartGuardLocally() const;
    bool CanMaintainNetworkGuard() const;
    void TryBeginGuard();
    void SendGuardIntent(bool Raised);
    const FColdSteelItem* ResolveGuardItem(const UColdSteelStatusModel* Profile,EMeleeGuardHost& OutHost,FString& OutOffhandId) const;
    void SyncRuneSwordMirrors() const;
    void EnsureAudioLoaded();
    void PlayLocalGuardSound(bool bParried) const;
    void BroadcastGuardClash(bool bParried,const AActor* Attacker);
    float ConsumeHitstop(float Delta);
    FName KukriGuardClipName() const;
    FName KukriGuardHitClipName() const;
    FName KukriGuardBreakClipName() const;

    TWeakObjectPtr<AFPSGAMECharacter> Character;
    EMeleeGuardHost ActiveHost=EMeleeGuardHost::None;
    FString ActiveWeaponInstance;
    FString DualOffhandInstance;
    FMeleeModifiers ActiveModifiers;
    float ActiveShieldStaminaMultiplier=1.f;
    float ActiveShieldParryMultiplier=1.f;
    float ActiveShieldMoveSpeedMultiplier=1.f;
    float ActiveShieldRaiseSpeedMultiplier=1.f;

    bool bGuardHeld=false;
    bool bGuarding=false;
    bool bReturningGuard=false;
    bool bGuardReacting=false;
    bool bGuardBreakPose=false;
    bool bNetworkGuardParried=false;
    bool bDualKukriPose=false;

    float GuardPoseTime=0.f;
    float GuardReactionRate=1.f;
    float GuardFeedbackStrength=0.f;
    float GuardHitstopRemaining=0.f;

    double GuardStartedAt=0.;
    double GuardReleasedAt=-100.;
    double GuardFeedbackAt=-100.;
    double NetworkGuardRaisedAt=-100.;
    double NetworkGuardLoweredAt=-100.;
    double ParryChainGraceUntil=-100.;

    uint32 GuardIntentSerial=0;
    uint32 ServerGuardIntentSerial=0;

    // Hammer, Kukri & Shield sub-clip state
    FName ToolGuardClip=NAME_None;
    float ToolGuardAge=0.f;
    FName KukriGuardClip=NAME_None;
    float KukriGuardAge=0.f;
    FName ShieldGuardClip=NAME_None;
    float ShieldGuardAge=0.f;

    UPROPERTY(Transient) TObjectPtr<USoundBase> BlockSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BlockSoundAlternate;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ShieldBlockSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ParrySound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ShieldParrySound;
    bool bAudioLoaded=false;
};
