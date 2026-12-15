#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "M16DawnVerdictComponent.generated.h"

class AActor;
class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USceneComponent;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FM16DawnVerdictNetState
{
    GENERATED_BODY()

    UPROPERTY() bool bEquipped = false;
    UPROPERTY() FString EquippedInstance;
    UPROPERTY() FString StackOwnerInstance;
    UPROPERTY() uint8 Stacks = 0;
    UPROPERTY() double DecayEndServerTime = 0.0;
    UPROPERTY() double WaveCooldownEndServerTime = 0.0;
    UPROPERTY() uint32 Revision = 0;
};

USTRUCT()
struct FM16DawnMeshMIDSet
{
    GENERATED_BODY()
    TWeakObjectPtr<USkeletalMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Crystal;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Emissive;
    float LastReady = -1.f;
    float LastCooldownDim = -1.f;
    float LastSurge = -1.f;
    float LastAdsDim = -1.f;
};

struct FM16DawnBurstWindow
{
    uint32 FirstSequence = 0;
    uint8 ExpectedCount = 3;
    TArray<uint32, TInlineAllocator<4>> HitSequences;
    bool bResolved = false;
    double CreatedAt = 0.0;
};

struct FM16DawnHealHaloRig
{
    TWeakObjectPtr<UStaticMeshComponent> HaloMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> HaloMID;
    FVector BaseLocation = FVector::ZeroVector;
};

struct FM16DawnActiveWaveVFX
{
    double StartTime = 0.0;
    float Duration = 1.42f;
    FVector ImpactLocation = FVector::ZeroVector;
    FVector GroundLocation = FVector::ZeroVector;
    TWeakObjectPtr<USceneComponent> RootComp;
    TWeakObjectPtr<UStaticMeshComponent> CoreMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> CoreMID;
    TWeakObjectPtr<UStaticMeshComponent> ShockRingMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> ShockRingMID;
    TWeakObjectPtr<UStaticMeshComponent> DomeMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> DomeMID;
    TWeakObjectPtr<UStaticMeshComponent> SigilMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> SigilMID;
    TWeakObjectPtr<UStaticMeshComponent> CurtainMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> CurtainMID;
    TWeakObjectPtr<UNiagaraComponent> PulseBurstComp;
    TWeakObjectPtr<UNiagaraComponent> MotesComp;
    TWeakObjectPtr<UPointLightComponent> FlashLight;
    TArray<FM16DawnHealHaloRig> HealHalos;

    void DestroyAll();
};

/** Replicated gameplay & AAA VFX controller for M16A2 Legendary Body "晨曦裁决 · 圣契枪身系统":
 *  - Server-authoritative "圣律共鸣" (Sacred Cadence):
 *      * Landing a complete 3-round burst hit grants +1 stack (max 5).
 *      * Single-layer rolling 5.0 s decay: expiry decrements ONLY 1 stack and restarts 5.0 s if Stacks > 0.
 *      * Per stack: +5% Crit Damage (up to +25%) & -10% inter-burst delay (up to -50%).
 *      * At 5 stacks & off 10 s internal CD (zero mana): next complete 3-round burst hit detonates a
 *        3.5 m "圣辉净化波" (Radiant Purification Wave) at impact — INT(primary)+WIS(secondary) magic damage
 *        + heals ALL living friendly units inside 3.5 m for 25% of damage!
 *  - Client-only 1P/3P presentation (ZERO Dedicated Server tick/VFX/audio):
 *      * Drives M_M16Dawn_Emissive & M_M16Dawn_Crystal + 3D vent radiance plumes:
 *        dazzling radiant gold when Ready to Trigger (5 stacks, off CD), visibly dimmed during 10 s CD,
 *        and ADS anti-glare protected!
 *      * Choreographs 7-layer AAA 3.5 m Radiant Purification Wave + Niagara + unshadowed light + 48kHz audio. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UM16DawnVerdictComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UM16DawnVerdictComponent();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

    // ── Lifecycle & Combat Entry Points ──
    void Configure(const UColdSteelStatusModel* InProfile);
    void NotifyBurstStarted(uint32 FirstShotSequence, uint8 BurstCount = 3);
    void NotifyShot();
    void NotifyBulletHitAuthority(uint32 FireSequence, const FVector& ImpactLocation, AActor* HitActor, UColdSteelStatusModel* AuthorityModel);
    void NotifyWorldWeaponChanged();
    void HandleOwnerDeath();
    void ReduceCooldownAuthority(float Seconds);

    // ── Queries (Client & Authority) ──
    bool IsEquipped() const;
    int32 GetStacks() const { return static_cast<int32>(State.Stacks); }
    float StackDecayRemainingSeconds() const;
    float WaveCooldownRemainingSeconds() const;
    bool IsWaveCooldownActive() const { return WaveCooldownRemainingSeconds() > 0.01f; }
    bool IsWaveReady() const;
    float GetCritDamageBonus() const;
    float GetBurstDelayMultiplier() const;

    static const UM16DawnVerdictComponent* FromActor(const AActor* Actor);
    static float CritDamageBonusFor(const AActor* Actor);
    static float BurstDelayMultiplierFor(const AActor* Actor);

protected:
    UFUNCTION() void OnRep_State();
    UFUNCTION(Server, Reliable) void ServerNotifyBurstStart(uint32 FirstShotSequence, uint8 BurstCount);
    UFUNCTION(NetMulticast, Unreliable) void MulticastSpawnPurificationWave(
        FVector_NetQuantize ImpactLocation,
        FVector_NetQuantize GroundLocation,
        const TArray<FVector_NetQuantize>& HealedAllyLocations);

private:
    double ServerClock() const;
    const UColdSteelStatusModel* ResolveModel() const;
    bool NoAbilityCooldown() const;
    bool IsEquippedOnAuthority(FString* OutInstance = nullptr) const;
    void RecordBurstStartAuthority(uint32 FirstShotSequence, uint8 BurstCount);
    void DetonatePurificationWaveAuthority(const FVector& ImpactLocation, AActor* PrimaryHitActor, UColdSteelStatusModel* AuthorityModel);
    void ScheduleDecayTimerAuthority(float DelaySeconds);
    void ScheduleCooldownTimerAuthority(float DelaySeconds);
    void OnStackDecayTimerFired();
    void OnWaveCooldownExpired();
    void OnStateChangedLocal();

    // ── Client-Only Visual & Audio Helpers ──
    void WakePresentationTick();
    void EnsureClientAssetsLoaded();
    void RefreshCachedWorldMeshes();
    void PushParametersToMesh(USkeletalMeshComponent* Mesh, FM16DawnMeshMIDSet& Cache, float ReadyGlow, float CooldownDim, float Surge, float AdsDim);
    void UpdateVentRadiance(USkeletalMeshComponent* Mesh, TWeakObjectPtr<UStaticMeshComponent>& CompSlot,
        TObjectPtr<UMaterialInstanceDynamic>& MIDSlot, float& LastIntensity, float& LastAdsDim,
        bool bVisible, bool bFirstPerson, float ReadyIntensity, float AdsDim);
    void HideVentRadiance();
    void SpawnPurificationWaveClient(const FVector& ImpactLocation, const FVector& GroundLocation, const TArray<FVector_NetQuantize>& HealedAllyLocations);
    void TickActiveWaves(double Now);
    void DestroyAllActiveWaves();
    FVector SampleGroundPoint(const FVector& Center, const AActor* ReferenceActor = nullptr) const;

    UPROPERTY(ReplicatedUsing=OnRep_State)
    FM16DawnVerdictNetState State;

    TWeakObjectPtr<const UColdSteelStatusModel> Profile;
    TArray<FM16DawnBurstWindow> RecentBursts;
    FTimerHandle DecayTimerHandle;
    FTimerHandle CooldownTimerHandle;

    // Client-only presentation state
    bool bLocalEquipped = false;
    bool bReceivedInitialState = false;
    bool bWasReadyClient = false;
    bool bLastAimingClient = false;
    bool bWorldMeshesDirty = true;
    bool bAssetsPreloaded = false;
    float NextWorldMeshScanTime = 0.f;
    float ShotSurge = 0.f;
    float SmoothedReadyGlow = 0.35f;
    float SmoothedCooldownDim = 0.f;
    float SmoothedVentIntensity = 0.f;
    float LastVent1PIntensity = -1.f;
    float LastVent1PAdsDim = -1.f;
    float LastVent3PIntensity = -1.f;
    float LastVent3PAdsDim = -1.f;
    double LastClientHudRefresh = 0.0;

    UPROPERTY(Transient) FM16DawnMeshMIDSet FirstPersonMIDs;
    UPROPERTY(Transient) TArray<FM16DawnMeshMIDSet> ThirdPersonMIDs;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> CachedWorldMeshes;

    TWeakObjectPtr<UStaticMeshComponent> VentRadiance1P;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> VentRadiance1PMID;
    TWeakObjectPtr<UStaticMeshComponent> VentRadiance3P;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> VentRadiance3PMID;

    // Preloaded VFX & Audio strong refs (client-only, null on Dedicated Server)
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> WaveDomeMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> WaveSigilMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> WaveShockRingMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> WaveCurtainMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> WaveCoreMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> HealHaloMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> VentRadianceMesh;

    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> WaveDomeMat;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> WaveSigilMat;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> WaveShockRingMat;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> WaveCurtainMat;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> WaveCoreMat;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> HealHaloMat;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> VentRadianceMat;

    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> WavePulseNiagara;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> WaveMotesNiagara;

    UPROPERTY(Transient) TObjectPtr<USoundBase> WaveSound2D;
    UPROPERTY(Transient) TObjectPtr<USoundBase> WaveSound3D;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ReadyChimeSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> AllyHealSound2D;
    UPROPERTY(Transient) TObjectPtr<USoundBase> AllyHealSound3D;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> WaveAttenuation;

    TArray<FM16DawnActiveWaveVFX> ActiveWaves;
};
