#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "HillsNightRaidSubsystem.generated.h"

class AActor;
class ATemperateHillsWorld;
class AChapelShrine;
class AHillsNightPortal;
class AFPSWeatherManager;
class ACharacter;
class AController;
class UDamageType;
class UMonsterCombatComponent;
class APawn;
class APlayerController;
class AHillsNightReplicationGate;
struct FHillsSavedRaider;
struct FStreamableHandle;
class FNetGUIDCache;
enum class EHillsRaidKind : uint8;

/** Server-owned night waves and kill progression; monster AI owns combat. */
UCLASS()
class FPSGAME_API UHillsNightRaidSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void OnWorldBeginPlay(UWorld& InWorld) override;
    virtual void Deinitialize() override;
    virtual void Tick(float Delta) override;
    virtual TStatId GetStatId() const override;
    /** Terrain-only pins; these do not expand the player's vegetation or rendering view radius. */
    void GetGroundPins(TArray<FVector>& Centers,FVector& Village,float& VillageRadius) const;
    bool Checkpoint();
    bool IsSessionReady() const {return bSessionReady&&!bRestorePending;}
    bool AreAssetsReady() const {return !bEnabled||bAssetsReady;}
    /** Prioritize the existing admission-critical request when a local entrance can be prepared separately. */
    void PrioritizeArrivalAssets();
    bool IsQuietForRemoteArrival() const;
    bool HasAssetPreparationFailed() const {return bAssetPreparationFailed;}
    bool IsEnabled() const {return bEnabled;}
    void RetryAssetPreparation();
    bool PrepareClientAdmission();
    bool HasClientAdmission() const {return bClientAdmissionConfirmed;}
    void ConfirmClientAdmission() {bClientAdmissionConfirmed=true;}
    bool IsViewerPrepared(const AActor* Viewer) const;
    bool IsNightRaidActive() const { return bEnabled && bNight; }
    int32 GetLivingRaiderCount() const;
    int32 AvailableSpawnSlots() const;
    void TrackLordSummon(ACharacter& Summon);
    bool HasUnresolvedInvasion() const;
    void RegisterStatusShrine(AChapelShrine& Source);
    const AChapelShrine* GetStatusShrine() const;
    /** Unset on authority until the saved clock and invasion state have been applied. */
    TOptional<bool> GetVillageAlert() const;
private:
    bool RestoreSession();
    bool UpdateNightClock(double Now);
    void RestoreActors();
    ACharacter* RestoreRaider(const FHillsSavedRaider& Saved);
    void WorldTearingDown(UWorld* World);
    ACharacter* CreateRaider(EHillsRaidKind Kind,const FTransform& Transform,int32 OriginSerial,float SavedHealth=-1.f,int32 SavedLoadoutSeed=0);
    UFUNCTION() void RaiderDamaged(AActor* DamagedActor,float Damage,const UDamageType* DamageType,AController* Instigator,AActor* Causer);
    EHillsRaidKind NextReinforcementKind(bool bLord);
    EHillsRaidKind NextOrdinaryKind();
    UPROPERTY() TObjectPtr<class UHillsNightRaidSave> PendingSave;
    FString SaveSlot;
    bool bClockRestored=false,bSessionReady=false,bRestorePending=false,bSaveWritable=true;
    void SaveRaiderChange(EHillsRaidKind Kind);
    bool bFrameCheckpointPending=false;
    double NextCheckpoint=0.;
    enum class ESpawnResult : uint8
    {Spawned,PlayerNearby,NavigationPending,NoNavigation,NoSpawnFloor,NoShrineApproach,NoRoute,Occupied,SpawnRejected,MissingController};
    void PrepareAssets(bool bPrioritize=false);
    void AssetsReady();
    void ReleaseNetworkLoadingPolicy();
    bool ChoosePortalSite();
    bool IsPortalSpaceClear(const FVector& Ground) const;
    bool IsPlayerNear(const FVector& Point,float Distance) const;
    ESpawnResult SpawnOne(EHillsRaidKind Kind,int32 BlockedReinforcementAttempts);
    static const TCHAR* SpawnResultName(ESpawnResult Result);
    int32 LivingCount() const;
    void UpdateInvokers();
    void UpdateReplicationGates();
    TMap<TWeakObjectPtr<APlayerController>,TWeakObjectPtr<AHillsNightReplicationGate>> ReplicationGates;
    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AChapelShrine> Shrine;
    TWeakObjectPtr<AFPSWeatherManager> Weather;
    TWeakObjectPtr<AHillsNightPortal> Portal;
    struct FRaider
    {
        TWeakObjectPtr<ACharacter> Character;
        TWeakObjectPtr<UMonsterCombatComponent> Combat;
        EHillsRaidKind Kind{};
        int32 OriginSerial=MIN_int32;
        bool Defeated=false;
    };
    TArray<FRaider> Raiders;
    TArray<TWeakObjectPtr<UMonsterCombatComponent>> LordSummons;
    TArray<TWeakObjectPtr<APawn>> PlayerInvokers;
    UPROPERTY() TArray<TSubclassOf<ACharacter>> MonsterClasses;
    TArray<EHillsRaidKind> NormalPool;
    struct FNormalFamily { TArray<EHillsRaidKind> Variants; };
    TArray<FNormalFamily> NormalRotation;
    uint32 NormalDraw=0;
    TArray<EHillsRaidKind> ElitePool;
    TArray<EHillsRaidKind> LordPool;
    uint32 EliteDraw=0;
    FName LastEliteSpawned=NAME_None;
    uint32 LordDraw=0;
    FName LastLordSpawned=NAME_None;
    TSharedPtr<FStreamableHandle> Preload;
    TSharedPtr<FStreamableHandle> LordEffectPreload;
    TWeakPtr<FNetGUIDCache> PreparedNetCache;
    uint8 PreviousNetLoadMode=0;
    int32 AssetLoadFailures=0;
    bool bClientAdmissionConfirmed=false;
    void RecordAssetFailure(const FString& Asset);
    bool bAssetPreparationFailed=false;
    FRandomStream Random;
    FVector PortalSite=FVector::ZeroVector;
    FRotator PortalFacing=FRotator::ZeroRotator;
    bool bEnabled=true,bAssetsReady=false,bNight=false,bClockInitialized=false,bSiteChosen=false;
    int32 NightSerial=MIN_int32,SpawnedThisNight=0,WaveRemaining=0;
    int32 SpawnFailures=0,GroundWaitAttempts=0;
    struct FReinforcementRetry
    {
        int32 BlockedAttempts=0;
        double NextAttempt=0.;
    };
    FReinforcementRetry EliteRetry,LordRetry;
    bool bOrdinaryTurn=false;
    static constexpr int32 MaxLiveRaiders = 36;
    int32 MaxAlive=MaxLiveRaiders,WaveSize=3;
    int32 NormalsPerElite=8,ElitesPerLord=3;
    int32 NormalSpawnedThisNight=0,NormalKills=0,EliteKills=0,PendingElites=0;
    bool bLordSpawned=false,bLordKilled=false;
    float NightStart=19.f,NightEnd=6.f,WaveInterval=30.f,WarmupSeconds=12.f,Durability=1800.f;
    double NextUpdate=0.,NextPortalAttempt=0.,NextSpawn=0.,NextWave=0.,NextPlacementLog=0.;
    double NextAssetAttempt=0.,NextSpawnLog=0.;
    void PublishVillageRaidStatus(UWorld& World);
    TOptional<bool> PublishedVillageAlert;
};
