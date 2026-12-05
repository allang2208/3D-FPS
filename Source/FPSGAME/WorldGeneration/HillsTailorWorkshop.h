#pragma once

#include "../Building/VoxelBuildPrefabActor.h"
#include "HillsTailorWorkshop.generated.h"

class ATemperateHillsWorld;

/** Functional tailoring workbench spawned inside the repaired Village Tailor Shop (Plot 08). */
UCLASS()
class FPSGAME_API AHillsTailorWorkshop : public AVoxelBuildPrefabActor
{
    GENERATED_BODY()
public:
    AHillsTailorWorkshop();

    static FTransform GetStationTransform(const AActor& TailorShopSite);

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
