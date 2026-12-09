#pragma once

#include "../Building/VoxelBuildPrefabActor.h"
#include "HillsTavernCookingStation.generated.h"

class ATemperateHillsWorld;

/** Public interactive cooking workbench spawned inside the repaired Village Tavern 1F Kitchen. */
UCLASS()
class FPSGAME_API AHillsTavernCookingStation : public AVoxelBuildPrefabActor
{
    GENERATED_BODY()
public:
    AHillsTavernCookingStation();

    static FTransform GetStationTransform(const AActor& TavernShell);
    static void AddAssetPaths(TArray<FSoftObjectPath>& Out);

    void ApplyVillageState();
    virtual bool IsSceneStation() const override { return true; }
    virtual bool IsSceneStationAvailable() const override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void OnRep_Configuration() override;
    virtual void OnRep_Owner() override;

private:
    void BindVillage();
    void RefreshStation();
    FIntVector StationCell() const;

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    FTimerHandle BindTimer;
};
