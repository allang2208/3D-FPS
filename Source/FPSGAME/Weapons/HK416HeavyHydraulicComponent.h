#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "HK416HeavyHydraulicComponent.generated.h"

class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class USkeletalMeshComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FHK416HeavyHydraulicState
{
    GENERATED_BODY()
    UPROPERTY() int32 StabilizeStacks = 0;               // 0..6 ("液压稳压" stacks: -5% recoil, +5% armor pen per stack)
    UPROPERTY() int32 ConsecutiveShots = 0;              // 0..4 shots accumulated toward next stack (5 shots/stack)
    UPROPERTY() double StabilizeDecayAtServerTime = 0.;  // > Now => next single-stack decay timestamp (0 when frozen)
    UPROPERTY() float FrozenDecayRemaining = 0.f;        // Preserved remaining decay time while "重穿模式" freezes decay
    UPROPERTY() double HeavyPierceEndServerTime = 0.;    // > Now => 15s "重穿模式" active
    UPROPERTY() double CooldownEndServerTime = 0.;       // > Now => 15s cooldown after "重穿模式" ends
    UPROPERTY() FString EquippedInstance;                // Currently wielded Heavy Hydraulic rifle InstanceId
    UPROPERTY() bool bEquipped = false;
    UPROPERTY() uint32 Revision = 0;
    UPROPERTY() uint32 SlotFlashSerial = 0;
    /** 0=None, 1=EnterHeavyPierce, 2=EndHeavyPierce */
    UPROPERTY() uint8 LastTransitionCue = 0;
};

USTRUCT()
struct FHK416HeavyHydraulicMIDCache
{
    GENERATED_BODY()
    TWeakObjectPtr<USkeletalMeshComponent> Mesh;
    int32 PistonSlotIdx = INDEX_NONE;
    int32 ThermalBarrelSlotIdx = INDEX_NONE;
    int32 ThermalCoreSlotIdx = INDEX_NONE;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PistonMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ThermalBarrelMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ThermalCoreMID;
    float LastHeatGlow = -1.f;
    float LastPierceMode = -1.f;
    float LastAdsDim = -1.f;
    FVector LastPistonOffset = FVector(999.f);
};

USTRUCT()
struct FHK416HeavyBeamSlot
{
    GENERATED_BODY()
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MID;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ImpactLight;
    bool bActive = false;
    bool bFirstPersonOrigin = false;
    float Age = 0.f;
    float LengthM = 1.f;
    float StackAlpha = 0.f;
};

/** Server-authoritative passive ("液压稳压") + G-key active ("重穿模式") + 1P/3P hydraulic piston,
 *  thermal barrel glow, thick kinetic AP beam & melee impact sound driver for HK416 Legendary
 *  "液压重锤重工系统" (Concept F — Valkyrie Heavy Industry).
 *
 *  Dedicated Server runs authoritative stacks, timers, replication & combat queries ONLY (zero visuals/audio/UI). */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UHK416HeavyHydraulicComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UHK416HeavyHydraulicComponent();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void Configure(const UColdSteelStatusModel* InProfile);
    void NotifyWorldWeaponChanged();
    void HandleOwnerDeath();

    /** Called on EVERY fired shot while wielding Heavy Hydraulic:
     *  - Server authority (Host FireShot + ServerRememberGenericLaunch): increments 5-shot counter -> +1 stack (max 6)
     *    and refreshes 5s decay (or frozen remaining time during Heavy Pierce).
     *  - Client local: triggers 0ms hydraulic piston slam, thermal heat kick, and local stack prediction. */
    void NotifyShotAuthority();
    void NotifyShotVisual(bool bHeavyPierceShot);

    /** G-key active trigger (mirrors UHK416SilentHunterPulseComponent / URuneOrbBladesComponent). */
    UFUNCTION(BlueprintCallable, Category="HK416 Heavy Hydraulic") void Trigger();

    /** Server-authoritative activation of 15s "重穿模式". */
    bool ActivateHeavyPierceAuthority();

    /** Shortens active 15s cooldown (hooked into UColdSteelStatusModel::ReduceAllAbilityCooldowns). */
    void ReduceCooldown(float Seconds, bool bNotifyReduction = false);

    /** Spawns thick blazing molten-gold/orange kinetic AP tracer beam (1P & 3P, skipped on DS). */
    void SpawnHeavyPierceBeam(const FVector& Start, const FVector& End, float InitialAge = 0.f, bool bFirstPersonOrigin = true);

    /** Plays tactile melee impact sound when a Heavy Piercing round strikes an enemy (2D local + 3D multicast). */
    void NotifyHeavyPierceEnemyHit(const FVector& ImpactPoint, bool bLocalShooter);

    // Live queries for HUD / Combat / Firing / Multiplayer
    bool IsWeaponActiveForG() const;
    bool CanActivateHeavyPierce() const;
    bool IsEquipped() const { return bLocalEquipped || State.bEquipped; }
    bool IsHeavyPierceActive() const;
    bool IsCooldownActive() const;

    int32 StabilizeStacks() const;
    int32 ShotsToNextStack() const;
    float StabilizeDecayRemainingSeconds() const;
    bool IsStabilizeFrozen() const { return StabilizeStacks() > 0 && IsHeavyPierceActive(); }
    float HeavyPierceRemainingSeconds() const;
    float CooldownRemainingSeconds() const;
    float CooldownFraction() const;
    uint32 SlotFlashRevision() const { return State.SlotFlashSerial + LocalSlotFlashSerial; }

    float RecoilMultiplier() const;
    float ArmorPenetrationBonus() const;

    // Static convenience accessors
    static const UHK416HeavyHydraulicComponent* From(const UColdSteelStatusModel* Model);
    static const UHK416HeavyHydraulicComponent* FromActor(const AActor* Actor);
    static bool IsHeavyPierceActiveFor(const AActor* Actor);
    static float RecoilMultiplierFor(const AActor* Actor);
    static float ArmorPenetrationBonusFor(const AActor* Actor);

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(ReplicatedUsing=OnRep_State) FHK416HeavyHydraulicState State;
    UFUNCTION() void OnRep_State();
    UFUNCTION(Server, Reliable) void ServerTriggerHeavyPierce();
    UFUNCTION(Client, Reliable) void ClientHeavyPierceRejected();
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlayHeavyPierceImpact(const FVector_NetQuantize& ImpactPoint);

    const UColdSteelStatusModel* ResolveModel() const;
    bool NoAbilityCooldown() const;
    double ServerClock() const;
    bool IsEquippedOnAuthority(FString* OutInstance = nullptr) const;
    void TickAuthorityState(double Now);
    void NotifyStatusTilesIfChanged(bool bForce = false);

    // Client-only presentation helpers
    void WakePresentationTick();
    void HandleStateTransitionCues();
    void RefreshCachedWorldMeshes();
    bool HasActiveBeams() const;
    void UpdateBeams(float DeltaTime, float AdsAlpha);
    void HideAllBeams();
    void PushParametersToMesh(USkeletalMeshComponent* Mesh, FHK416HeavyHydraulicMIDCache& Cache,
                              float HeatGlow, float PierceMode, float AdsDim, float PistonStrokeCM);

    TWeakObjectPtr<const UColdSteelStatusModel> Profile;
    bool bLocalEquipped = false;
    bool bWorldMeshesDirty = true;
    float NextWorldMeshScanTime = 0.f;
    double LastAuthorityShotAt = -100.;

    // Client-side 0ms prediction
    double LocalPredictedPierceUntil = 0.;
    double LocalPredictedPendingUntil = 0.;
    double LastClientTriggerRpcAt = -10.;
    bool bLocalPredictedCuePlayed = false;
    bool bReceivedInitialState = false;
    uint32 LocalSlotFlashSerial = 0;

    // Visual dynamics (client-only)
    uint32 PresentedRevision = 0;
    float CurrentHeatGlow = 0.f;
    float ShotHeatKick = 0.f;
    float PistonStrokeCM = 0.f;
    float PistonVelocity = 0.f;
    double LastMeleeHitAudioAt = -10.;

    int32 LastNotifiedStacks = -1;
    bool bLastNotifiedPierce = false;

    USoundAttenuation* GetOrCreate3DAttenuation();

    UPROPERTY(Transient) TObjectPtr<UStaticMesh> CachedBeamMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> CachedBeamMat;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SoundMeleeHit;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SoundHeavyModeCue;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Cached3DAttenuation;

    UPROPERTY(Transient) FHK416HeavyHydraulicMIDCache FirstPersonCache;
    UPROPERTY(Transient) TArray<FHK416HeavyHydraulicMIDCache> ThirdPersonCaches;
    TArray<TWeakObjectPtr<USkeletalMeshComponent>> CachedWorldMeshes;

    static constexpr int32 BeamPoolSize = 6;
    UPROPERTY(Transient) TArray<FHK416HeavyBeamSlot> BeamPool;
    int32 NextBeamSlot = 0;
};
