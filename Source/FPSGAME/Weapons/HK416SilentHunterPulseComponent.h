#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "HK416SilentHunterPulseComponent.generated.h"

class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMeshComponent;
class UPrimitiveComponent;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;

USTRUCT()
struct FHK416SilentHunterState
{
    GENERATED_BODY()
    UPROPERTY() int32 Charges = 0;                   // Stored "猎手" activations (0..MaxHunterCharges, +1 per kill)
    UPROPERTY() double StealthEndServerTime = 0.;    // > Now => currently in 10s "猎手" optical stealth
    UPROPERTY() double CooldownEndServerTime = 0.;   // > Now => 5s activation CD (starts ON ENTERING stealth)
    UPROPERTY() double EmergenceEndServerTime = 0.;  // > Now => 5s "现身" ambush buff (+50% ATK/MATK, +25% CritDmg, refreshable)
    UPROPERTY() FString ChargeOwnerInstance;         // Silent Hunter rifle InstanceId that owns stored Charges
    UPROPERTY() FString EquippedInstance;            // Currently held Silent Hunter rifle InstanceId (empty if stowed)
    UPROPERTY() bool bEquipped = false;
    UPROPERTY() uint32 Revision = 0;
    UPROPERTY() uint32 SlotFlashSerial = 0;          // Incremented on CD reduction or charge gain for HUD quick-slot pulse
    /** 0=None, 1=EnterStealth, 2=BreakToEmergence, 3=NaturalFade, 4=ChargeGained */
    UPROPERTY() uint8 LastTransitionCue = 0;
};

USTRUCT()
struct FHK416PulseMIDCache
{
    GENERATED_BODY()
    TWeakObjectPtr<USkeletalMeshComponent> Mesh;
    int32 PulseSlotIndex = INDEX_NONE;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PulseMID;
    float LastShotWavePos = -99.f;
    float LastShotSurge = -99.f;
    float LastAdsDim = -99.f;
    float LastHunterGlow = -99.f;
};

USTRUCT()
struct FHK416CloakedMeshRecord
{
    GENERATED_BODY()
    TWeakObjectPtr<UMeshComponent> Comp;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInterface>> SavedOverrides;
    bool bSavedCastShadow = true;
    bool bSavedCastHiddenShadow = false;
    bool bFirstPerson = false;
};

USTRUCT()
struct FHK416HiddenGroomRecord
{
    GENERATED_BODY()
    TWeakObjectPtr<UPrimitiveComponent> Comp;
    bool bSavedHiddenInGame = false;
};

/** Server-authoritative active G-key skill + 1P/3P client VFX driver for HK416 Legendary
 *  "寂静猎手消音一体化系统":
 *  - Killing an enemy while wielding Silent Hunter stores +1 "猎手" charge (max 3; does NOT
 *    auto-trigger stealth so sustained automatic fire never wastes invisibility).
 *  - Pressing G consumes 1 stored charge to enter 10s "猎手" optical stealth (Mimic Crystal cloak
 *    on both 1P and 3P, AI sight drop, +20% movement speed) and immediately begins a 5s cooldown.
 *    Cannot re-enter while already in "猎手" stealth.
 *  - Any attack / fire / spell launch immediately breaks stealth, granting/refreshing 5s "现身" ambush buff
 *    (+50% ATK & MATK, +25% Crit Damage) without resetting the running 5s cooldown.
 *  - Weapon orange pulse glow adapts dynamically: heightened (1.65x) when Hunter can be activated
 *    (Charges > 0 & CD ready), dimmed (0.24x) when 0 charges or cooling down, suppressed (0.0x)
 *    while cloaked, plus firing shockwaves and 1P ADS anti-glare dimming.
 *  - Dedicated Server runs authoritative timers/stats/replication only (zero MIDs/cloak/audio/UI). */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UHK416SilentHunterPulseComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UHK416SilentHunterPulseComponent();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void Configure(const UColdSteelStatusModel* InProfile);
    void NotifyShot();
    void NotifyWorldWeaponChanged();
    void HandleOwnerDeath();

    /** Server-authoritative kill reward: stores +1 "猎手" charge (up to 3) while wielding Silent Hunter. */
    void NotifyKillAuthority(AActor* Victim);

    /** G-key active trigger (mirrors URuneOrbBladesComponent::Trigger / UStarMarrowComponent::Trigger). */
    UFUNCTION(BlueprintCallable, Category="HK416 Silent Hunter") void Trigger();

    /** Server-authoritative activation: consumes 1 charge, enters 10s "猎手" stealth, starts 5s CD. */
    bool ActivateHunterStealthAuthority();

    /** Breaks "猎手" stealth on any attack / fire / spell launch action (grants 2s "现身").
     *  Safe on both authoritative Server and local owning Client (client predicts uncloak + sends Reliable RPC). */
    void NotifyOffensiveAction();

    /** Server-authoritative stealth break (idempotent if not currently stealthed). */
    void BreakHunterStealthAuthority();

    /** Shortens active 5s cooldown (hooked into UColdSteelStatusModel::ReduceAllAbilityCooldowns). */
    void ReduceCooldown(float Seconds, bool bNotifyReduction = false);

    /** Live active-weapon check shared by HUD G-slot visibility and G-key dispatch (mirrors SwordEquipped). */
    bool IsWeaponActiveForG() const;
    bool CanActivateHunter() const;
    bool IsEquipped() const { return bLocalEquipped || State.bEquipped; }
    bool IsStealthed() const;
    bool IsEmergenceActive() const;
    bool IsCooldownActive() const;
    bool IsHunterReady() const;

    int32 AvailableCharges() const;
    int32 MaxCharges() const;
    float StealthRemainingSeconds() const;
    float EmergenceRemainingSeconds() const;
    float CooldownRemainingSeconds() const;
    float CooldownFraction() const;
    uint32 SlotFlashRevision() const { return State.SlotFlashSerial + LocalSlotFlashSerial; }

    float MoveSpeedMultiplier() const;
    float AttackMultiplier() const;
    float CritDamageBonus() const;

    /** Unwraps temporary cloak MID overrides so 3P equipment capture always stores true base materials. */
    UMaterialInterface* ResolveUncloakedMaterial(const UMeshComponent* Mesh, int32 Slot, UMaterialInterface* Fallback) const;

    // Static convenience accessors for Combat / Movement / AI / HUD
    static const UHK416SilentHunterPulseComponent* From(const UColdSteelStatusModel* Model);
    static const UHK416SilentHunterPulseComponent* FromActor(const AActor* Actor);
    static bool IsStealthedActor(const AActor* Actor);
    static float MoveSpeedMultiplierFor(const AActor* Actor);
    static float AttackMultiplierFor(const UColdSteelStatusModel* Model);
    static float CritDamageBonusFor(const AActor* Actor);
    static void NotifyOffensiveActionForActor(AActor* Actor);

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(ReplicatedUsing=OnRep_State) FHK416SilentHunterState State;
    UFUNCTION() void OnRep_State();
    UFUNCTION(Server, Reliable) void ServerTriggerHunterStealth();
    UFUNCTION(Client, Reliable) void ClientHunterTriggerRejected();
    UFUNCTION(Server, Reliable) void ServerBreakHunterStealth();

    const UColdSteelStatusModel* ResolveModel() const;
    bool NoAbilityCooldown() const;
    double ServerClock() const;
    bool IsEquippedOnAuthority(FString* OutInstance = nullptr) const;
    void TickAuthorityState(double Now);
    void RefreshCharacterStats();
    void NotifyStatusTilesIfChanged(bool bForce = false);

    // Client-only presentation helpers
    USoundAttenuation* GetOrCreate3DAttenuation();
    void HandleStateTransitionCues();
    void PlayCloakCueSound(const TCHAR* SoundPath, bool bLocal2D);
    void ApplyCloakToMeshComponent(UMeshComponent* Mesh);
    void ApplyCloakVisuals();
    void RefreshCloakedMeshes();
    void RestoreCloakVisuals();
    void UpdateCloakFade(float DeltaTime, bool bTargetCloaked);
    void RefreshCachedWorldMeshes();
    void PushParametersToMesh(USkeletalMeshComponent* Mesh, FHK416PulseMIDCache& Cache,
                              float InShotWavePos, float InShotSurge, float InAdsDim, float InHunterGlow);

    TWeakObjectPtr<const UColdSteelStatusModel> Profile;
    bool bLocalEquipped = false;
    bool bWorldMeshesDirty = true;
    float NextWorldMeshScanTime = 0.f;
    float NextCloakMeshScanTime = 0.f;

    // Client-side local prediction for instant 0ms G-activation and ambush break before server round-trip
    double LocalPredictedStealthUntil = 0.;
    double LocalPredictedStealthPendingUntil = 0.;
    int32 LocalPredictedChargeDelta = 0;
    double LocalPredictedBreakUntil = 0.;
    double LocalPredictedEmergenceUntil = 0.;
    double LocalPredictedCooldownUntil = 0.;
    double LastClientTriggerRpcAt = -10.;
    double LastClientBreakRpcAt = -10.;
    uint32 LocalSlotFlashSerial = 0;

    // Pulse VFX state
    float ShotWavePos = -1.f;
    float ShotSurge = 0.f;
    float CurrentHunterGlow = 0.24f;

    // Cloak VFX state (client-only)
    uint32 PresentedRevision = 0;
    bool bReceivedInitialState = false;
    bool bCloakVisualsApplied = false;
    float CloakBlend = 0.f;
    bool bLastNotifiedStealth = false;
    bool bLastNotifiedEmergence = false;
    bool bAuthorityLastEmergence = false;

    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> CloakBaseMaterial;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CloakMID_1P;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CloakMID_3P;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SoundCloakEnter;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SoundCloakExit;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SoundShadowBreak;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Cached3DAttenuation;

    UPROPERTY(Transient) TArray<FHK416CloakedMeshRecord> CloakedMeshes;
    UPROPERTY(Transient) TArray<FHK416HiddenGroomRecord> HiddenGrooms;

    UPROPERTY(Transient) FHK416PulseMIDCache FirstPersonCache;
    UPROPERTY(Transient) TArray<FHK416PulseMIDCache> ThirdPersonCaches;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> CachedWorldMeshes;
};
