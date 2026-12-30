#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "HillsWildlifeGroups.h"
#include "WildlifeSubsystem.generated.h"

class AColdSteelAnimal;
class UWildlifeDistanceActivity;
struct FWildlifeSpecies;
struct FStreamableHandle;

struct FWildlifeGroundLoot
{
    FString Definition;
    int32 Count;
    FVector Origin;
    float Radius;
    float Angle;
    // Non-empty for a pre-positioned monster pickup, independent of harvest streaming.
    FString MonsterMap;
};

/**
 * Keeps an ambient population of wildlife around the players. Server only:
 * it also coordinates hills herds and crow flocks on the server.
 */
UCLASS()
class FPSGAME_API UWildlifeSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    static bool IsWildlifeMap(const UWorld* World);
    // The current fixed forest uses only the audited bear territories.
    // Do not opt other species or unrelated monsters into legacy hills rules.
    static bool SupportsGrizzlies(const UWorld* World);
#if WITH_EDITOR
    static bool AuditFixedDens(const ATemperateHillsWorld& Terrain,const class AForestVillageRegion& Region);
#endif
    static bool IsCatalogClass(const FSoftObjectPath& ClassPath);
    bool AllowsSpawnAt(const FVector& Point, double Radius);
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;
    virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

    /** Spawn one species next to the given player; used by the development panel. */
    UFUNCTION(BlueprintCallable, Category="Wildlife")
    int32 SpawnHerd(const FString& SpeciesId, const FVector& Near, int32 Count);

    UFUNCTION(BlueprintPure, Category="Wildlife")
    int32 GetLiveCount() const;

    void RegisterHillsGroup(const TArray<AColdSteelAnimal*>& Animals);
    void RegisterActivity(UWildlifeDistanceActivity* Activity);
    void UnregisterActivity(UWildlifeDistanceActivity* Activity);
    void BeginCorpse(ACharacter& Animal, const FWildlifeSpecies& Species);
    void DropLoot(const ACharacter& Animal, const FWildlifeSpecies& Species, const FVector& Ground);
    void QueueMonsterDrop(const FString& ItemId, const FVector& Position, float Yaw, const FString& Map);
    /** Commit queued deaths before travel/quit. Failure retains the queue for retry. */
    bool FlushLoot();
    static bool FlushPendingLoot(UWorld* World);
    void AlarmHillsGroup(AColdSteelAnimal* Animal, const FVector& Source);
    bool FindEscapeStep(const ACharacter& Animal, const FVector& Threat, FVector& Out);
    bool AllowsGrizzlyPatrol(const class UPathFollowingComponent* Follow, const FVector& Feet,
        const FVector& Home, float Radius);

private:
    bool PrepareAmbientClass(const FWildlifeSpecies& Row);
    TMap<FSoftObjectPath,TSharedPtr<FStreamableHandle>> AmbientClassLoads;
    TMap<FString,TSharedPtr<FStreamableHandle>> AmbientAudioLoads;
    bool IsDay() const;
    bool FindSpawnPoint(const FVector& Center, const struct FWildlifeSpecies& Species, FVector& OutLocation);
    bool ResolveSpawnCenter(const FWildlifeSpecies& Species, const FVector& Probe, FVector& OutLocation);
    void SpawnRiverbankBoars(const ATemperateHillsWorld& Terrain, const FWildlifeSpecies& Species,
        TConstArrayView<FVector> Players, const FVector& Center, int32 Wanted);
    struct FGrizzlyTerritory
    {
        TWeakObjectPtr<AActor> Resident;
        FVector Home = FVector::ZeroVector;
        double AvailableAt = 0.;
        int32 Attempts = 0;
        bool bEstablished = false;
    };
    TArray<FGrizzlyTerritory> GrizzlyTerritories;
    static constexpr double GrizzlyWakeDistance = 11500.;
    static constexpr double GrizzlySleepDistance = 13000.;
    int32 NextGrizzlyCell = 0;
    float GrizzlyAccumulator = 0.f;
    // A single short-lived navigation request, only for a remote den without tiles.
    TWeakObjectPtr<AActor> GrizzlyNavPin;
    int32 WarmingGrizzlyCell = INDEX_NONE;
    double GrizzlyPinDeadline = 0.;
    void ReleaseGrizzlyPin();
    void GrizzlyDied(const ACharacter& Bear);
    bool SpawnForestGrizzly(const ATemperateHillsWorld& Terrain, const FWildlifeSpecies& Species,
        TConstArrayView<FVector> Players, const FVector& Focus, bool bLocalOnly = false);
    void TickHillsGroups(TConstArrayView<FVector> LivingPlayers);
    ATemperateHillsWorld* FindHills();
    AActor* SpawnOne(const struct FWildlifeSpecies& Row, const FVector& Location, const FRotator& Facing,
        ESpawnActorCollisionHandlingMethod CollisionHandling = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
    void UpdateActivity(TConstArrayView<FVector> Players);
    void PruneAndDespawn(TConstArrayView<FVector> Players);
    void OnWorldBeginTearDown(UWorld* World);

    TArray<FWildlifeGroundLoot> PendingLoot;
    double NextLootAttempt = 0.;
    TArray<TWeakObjectPtr<AActor>> Spawned;
    // Also includes placed / development animals, without charging them to the natural population.
    TArray<TWeakObjectPtr<UWildlifeDistanceActivity>> ActivityMembers;
    TArray<FHillsWildlifeGroup> HillsGroups;
    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    float GroupAccumulator = 0.f;
    float SpawnAccumulator = 0.f;
    float DespawnAccumulator = 0.f;
    mutable float CachedDayValue = .5f;
    mutable double CachedDaySampleTime = -1000.;
    bool bLoggedMissingClass = false;
};
