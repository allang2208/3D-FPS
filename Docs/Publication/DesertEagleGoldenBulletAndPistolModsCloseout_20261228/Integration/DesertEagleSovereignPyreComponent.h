#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/NetSerialization.h"
#include "DesertEagleSovereignPyreComponent.generated.h"

class AActor;
class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UDesertEagleSovereignPyreComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USceneComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FGoldenBulletMarkRep
{
    GENERATED_BODY()

    UPROPERTY() uint8 ActiveCount = 0;
    UPROPERTY() uint16 MaxInterestHits = 0;
    UPROPERTY() double EarliestExpiresAt = 0.0;
    UPROPERTY() FVector_NetQuantize10 LocalEmbedOffset = FVector::ZeroVector;
    UPROPERTY() uint32 TickSerial = 0;
};

USTRUCT()
struct FDesertEaglePyreHudState
{
    GENERATED_BODY()

    UPROPERTY() uint8 ActiveMarksCount = 0;
    UPROPERTY() uint16 HighestInterestHits = 0;
    UPROPERTY() double EarliestExpiresAt = 0.0;
    UPROPERTY() uint32 Revision = 0;
};

/**
 * Target-owned replicated component attached to an enemy struck by Desert Eagle Sovereign Pyre's
 * last-round "Golden Bullet":
 *  - Server observes ALL incoming damage on the target via OnTakeAnyDamage (+10% interest per hit for 6 s).
 *  - Settles & detonates for massive True Damage (armor/shield bypassing) on 6 s expiry OR when the shooter
 *    finishes reloading their Desert Eagle (including switching away and switching back to reload).
 *  - Client renders overhead Royal Gold Targeting Crosshair + embedded gold bullet core + 28 orbiting
 *    floating golden particles + Niagara golden motes (zero render overhead on NM_DedicatedServer).
 */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UDesertEagleGoldenBulletMark : public UActorComponent
{
    GENERATED_BODY()
public:
    UDesertEagleGoldenBulletMark();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    static bool CanMarkTarget(AActor* Target, AActor* Shooter);
    static bool IsTargetDead(const AActor* Target);
    static UDesertEagleGoldenBulletMark* FindOrCreateOn(AActor* Target);

    void EmbedAuthority(
        AFPSGAMECharacter* Shooter,
        UDesertEagleSovereignPyreComponent* SourcePyre,
        const FString& WeaponInstance,
        uint32 FireSequence,
        const FVector& WorldImpactPoint,
        float BaseBulletDamage);

    /** Settles & detonates marks belonging to SourcePyre (+ optional matching WeaponInstance). */
    void SettleByShooterReloadAuthority(UDesertEagleSovereignPyreComponent* SourcePyre, const FString& WeaponInstance);

    /** Query active summary for a specific shooter's HUD. */
    void GatherShooterSummary(const UDesertEagleSovereignPyreComponent* SourcePyre, int32& OutCount, uint16& OutBestHits, double& OutEarliestExpire) const;

    bool HasActiveServerMarks() const { return !ServerMarks.IsEmpty(); }
    int32 ReplicatedActiveCount() const { return int32(Rep.ActiveCount); }
    int32 ReplicatedMaxInterestHits() const { return int32(Rep.MaxInterestHits); }

private:
    struct FServerEntry
    {
        TWeakObjectPtr<AFPSGAMECharacter> Shooter;
        TWeakObjectPtr<UDesertEagleSovereignPyreComponent> SourcePyre;
        FString WeaponInstance;
        uint32 FireSequence = 0;
        float BaseBulletDamage = 0.f;
        uint16 InterestHits = 0;
        double EmbeddedAt = 0.0;
        double ExpiresAt = 0.0;
        uint64 EmbedFrame = 0;
        FVector LocalEmbedPoint = FVector::ZeroVector;
    };

    TArray<FServerEntry> ServerMarks;
    bool bBoundTakeDamage = false;

    UPROPERTY(ReplicatedUsing=OnRep_Mark) FGoldenBulletMarkRep Rep;
    UFUNCTION() void OnRep_Mark();

    UFUNCTION() void OnOwnerTakeAnyDamage(
        AActor* DamagedActor, float Damage, const UDamageType* DamageType,
        AController* InstigatedBy, AActor* DamageCauser);

    double ServerClock() const;
    void SyncRepFromServerMarks();
    void NotifyAllShootersSummary(const TArray<FServerEntry>* ExtraEntries = nullptr);
    void DetonateEntryAuthority(const FServerEntry& Entry, bool bApplyDamage);
    FVector ResolveGroundBelow(const FVector& WorldPoint) const;

    // ── Client-only presentation (strictly skipped on NM_DedicatedServer) ──
    struct FMoteSeed
    {
        float BaseAngle = 0.f;
        float Radius = 45.f;
        float Speed = 1.f;
        float Phase = 0.f;
        float HeightSpan = 140.f;
        float Scale = 1.f;
        float Hot = 0.5f;
    };

    TWeakObjectPtr<UStaticMeshComponent> CrosshairMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> CrosshairMID;
    TWeakObjectPtr<UStaticMeshComponent> EmbedCoreMesh;
    TWeakObjectPtr<UMaterialInstanceDynamic> EmbedCoreMID;
    TWeakObjectPtr<UInstancedStaticMeshComponent> FloatingMotesISM;
    TWeakObjectPtr<UNiagaraComponent> AmbientMotesNiagara;
    TWeakObjectPtr<UPointLightComponent> MarkRimLight;

    UPROPERTY(Transient) TObjectPtr<USoundBase> CachedChimeSound;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> CachedChimeAtten;

    TArray<FMoteSeed> MoteSeeds;
    uint32 LastObservedTickSerial = 0;
    float CrosshairPop = 0.f;
    float VisualTime = 0.f;
    float LastInterestChimeTime = -10.f;

    void EnsureClientVisuals();
    void DestroyClientVisuals();
    void TickClientVisuals(float DeltaTime);
    void UpdateEnemyStatusBadge();
    void RefreshTickState();
};

/**
 * Player-owned Server-authoritative Legendary system for Desert Eagle .50 AE
 * "金色子弹 Golden bullet" (`de50_sovereign_pyre`):
 *  - Passive 1: Bullet Damage +50% (`shot_damage_mult = 1.5` in gunsmith.json).
 *  - Special ("末发金弹 · 复利叠息 · 终金结算"):
 *      * Last bullet in magazine (Single or Dual-Wield independently) fires a Golden Bullet with molten gold wake.
 *      * On hitting an enemy, deeply embeds into target with overhead Golden Crosshair & floating gold particles.
 *      * Over the next 6 s, EVERY other damage instance dealt to that enemy adds +10% damage multiplier.
 *      * On 6 s expiry, target death, OR when the player finishes reloading Desert Eagle, settles & detonates with
 *        golden light pillar, shockwave explosion & scattering gold spark particles for massive True Damage.
 *  - Passive 2 ("金弹回填" Weapon-Swap Combo):
 *      * Immediately after Golden Bullet settlement/detonation, directly refills that Desert Eagle's magazine
 *        to max capacity and skips/cancels reload animation — works even while stowed in the other weapon set!
 *  - Drives `PyrePressure`, `PyreArmed`, `AdsDim` on `M_DE50_Pyre_Core` (4-port vents blaze gold when last bullet
 *    is chambered or while Golden Bullet interest is ticking).
 *  - Zero render/VFX overhead on NM_DedicatedServer.
 */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UDesertEagleSovereignPyreComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UDesertEagleSovereignPyreComponent();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    void Configure(const UColdSteelStatusModel* InProfile);
    void NotifyWorldWeaponChanged();
    void NotifyAimStateChanged() { UpdateCoreMIDs(); }
    void HandleOwnerDeath();

    // Server-authoritative combat hooks
    void EmbedGoldenBulletAuthority(
        const FString& WeaponInstance,
        uint32 FireSequence,
        AActor* Target,
        const FVector& ImpactPoint,
        float BaseBulletDamage,
        bool bAlreadyKilledTarget);

    void NotifyDesertEagleReloadCompletedAuthority(const FString& WeaponInstance);
    void SyncActiveMarksSummaryAuthority();

    // Called by UDesertEagleGoldenBulletMark on authoritative detonation
    void BroadcastDetonationAuthority(
        AActor* Target,
        const FVector& ImpactPoint,
        const FVector& GroundPoint,
        float TrueDamage,
        uint16 InterestHits,
        bool bKilled);

    /** Automatically refills the specified Desert Eagle instance to max capacity & skips reload (works while held OR stowed). */
    void RefillDesertEagleToMaxAuthority(const FString& WeaponInstance);

    // Golden bullet tracer launch visual (client/listen-server)
    void NotifyGoldenBulletLaunch(const FVector& StartLoc, const FVector& EndLoc);
    // Client-authored fire events already passed the equipment relay. Never multicast these twice.
    void PlayObserverWake(const FVector& StartLoc,const FVector& EndLoc){SpawnWakeLocal(StartLoc,EndLoc);}

    // HUD & Status Tile queries (Single & Dual-Wield aware)
    bool IsLastRoundChamberedLocal() const;
    bool ShouldDeferEmptyAutoReload() const;
    int32 ActiveMarksCount() const { return int32(HudState.ActiveMarksCount); }
    int32 HighestInterestHits() const { return int32(HudState.HighestInterestHits); }
    float EarliestMarkRemainingSeconds() const;
    float AutoRefillHintRemainingSeconds() const;
    int32 LastAutoRefillMag() const { return CachedRefillMag; }
    int32 LastAutoRefillCapacity() const { return CachedRefillCap; }

    // Legacy G-key compatibility (returns false — Golden Bullet is fully passive/automatic)
    bool IsWeaponActiveForG() const { return false; }
    bool CanTriggerG() const { return false; }
    void Trigger() {}

    // Client-accessible detonation spawn helper (also usable by offline D3D12 visual QA)
    void SpawnDetonationVFXLocal(const FVector& ImpactPoint, const FVector& GroundPoint, uint16 InterestHits);

private:
    UPROPERTY(ReplicatedUsing=OnRep_HudState) FDesertEaglePyreHudState HudState;
    UFUNCTION() void OnRep_HudState();

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastGoldenWake(FVector_NetQuantize StartLoc, FVector_NetQuantize EndLoc);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastEmbedCue(FVector_NetQuantize WorldPoint);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastGoldenDetonation(FVector_NetQuantize ImpactPoint, FVector_NetQuantize GroundPoint, uint16 InterestHits);

    UFUNCTION(Client, Unreliable)
    void ClientGoldenDetonationNumber(AActor* Target, FVector_NetQuantize WorldPoint, float TrueDamage, uint16 InterestHits, bool bKilled);

    UFUNCTION(Client, Reliable)
    void ClientOnGoldenBulletAutoRefill(const FString& WeaponInstance, int32 NewMag, int32 NewVirtual, int32 MaxCapacity);

    TWeakObjectPtr<const UColdSteelStatusModel> Profile;
    TArray<TWeakObjectPtr<UDesertEagleGoldenBulletMark>> ActiveTargetMarks;

    // Cached HUD tile diffing
    bool bLastNotifiedReady = false;
    bool bLastNotifiedRefilled = false;
    uint8 LastNotifiedMarks = 0;
    uint16 LastNotifiedHits = 0;
    double LastHudRefreshTime = -10.0;
    double AutoRefillHintUntil = -10.0;
    double GoldenHoldEmptyUntil = -10.0;
    int32 CachedRefillMag = 0;
    int32 CachedRefillCap = 0;

    // Cached 1P/3P Core MID targets (eliminates 120 Hz GetComponents scans & redundant scalar writes)
    struct FCachedCoreMid
    {
        TWeakObjectPtr<USkinnedMeshComponent> Mesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> MID;
        uint8 SideKind = 0; // 0=Single, 1=DualRight, 2=DualLeft
        bool bOnlyOwnerSee = false;
        float LastPressure = -1.f;
        float LastArmed = -1.f;
        float LastAdsDim = -1.f;
    };
    TArray<FCachedCoreMid> CachedCoreMids;
    bool bCoreMidsDirty = true;

    // Transient molten golden wake pool (client-only)
    struct FWakeTrail
    {
        TWeakObjectPtr<UStaticMeshComponent> Comp;
        TWeakObjectPtr<UMaterialInstanceDynamic> MID;
        float Age = 0.f;
        float Duration = 0.72f;
        bool bActive = false;
    };
    TArray<FWakeTrail> WakePool;
    TWeakObjectPtr<UPointLightComponent> MuzzleFlashLight;
    float MuzzleFlashRemaining = 0.f;

    // Transient full Golden Detonation VFX rigs (client-only, survives monster death!)
    struct FBurstSpark
    {
        FVector Pos = FVector::ZeroVector;
        FVector Vel = FVector::ZeroVector;
        float MaxLife = 0.85f;
        float Scale = 1.f;
        float Hot = 0.7f;
    };

    struct FGoldenDetonationVFX
    {
        double StartTime = 0.0;
        float Duration = 1.15f;
        float InterestLevel = 0.f;
        FVector ImpactLoc = FVector::ZeroVector;
        FVector GroundLoc = FVector::ZeroVector;

        TWeakObjectPtr<USceneComponent> RootComp;
        TWeakObjectPtr<UStaticMeshComponent> OuterPillarMesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> OuterPillarMID;
        TWeakObjectPtr<UStaticMeshComponent> InnerPillarMesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> InnerPillarMID;
        TWeakObjectPtr<UStaticMeshComponent> CoreOrbMesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> CoreOrbMID;
        TWeakObjectPtr<UStaticMeshComponent> GroundRingMesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> GroundRingMID;
        TWeakObjectPtr<UStaticMeshComponent> AirRingMesh;
        TWeakObjectPtr<UMaterialInstanceDynamic> AirRingMID;
        TWeakObjectPtr<UInstancedStaticMeshComponent> BurstSparksISM;
        TWeakObjectPtr<UNiagaraComponent> BurstNiagaraComp;
        TWeakObjectPtr<UPointLightComponent> FlashLight;
        TArray<FBurstSpark> Sparks;

        void DestroyAll();
    };
    TArray<FGoldenDetonationVFX> ActiveDetonations;

    // Client-side asset pointers (loaded lazily on non-DedicatedServer)
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> PillarMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> ShockRingMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> CoreMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> SparkMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> PillarMatAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShockRingMatAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> CoreMatAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SparkMatAsset;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> BurstNiagaraAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> EmbedSoundAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> EmbedSound3DAsset;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> EmbedAttenAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> TickSound3DAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DetonateSound2DAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DetonateSound3DAsset;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> DetonateAttenAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSoundAsset;
    UPROPERTY(Transient) TObjectPtr<USoundBase> RefillMechSoundAsset;

    double ServerClock() const;
    const UColdSteelStatusModel* ResolveModel() const;
    void OnGoldenBulletAutoRefillLocal(const FString& WeaponInstance, int32 NewMag, int32 NewVirtual, int32 MaxCapacity);
    void EnsureClientAssetsLoaded();
    void SpawnWakeLocal(const FVector& StartLoc, const FVector& EndLoc);
    void UpdateCoreMIDs();
    void TickVisuals(float DeltaTime);
    void TickActiveDetonations(float DeltaTime, double Now);
    void DestroyAllDetonations();
    void NotifyStatusTilesIfChanged(bool bForce = false);
    void RefreshTickState();
    FVector ResolveGroundBelow(const FVector& WorldPoint) const;
};
