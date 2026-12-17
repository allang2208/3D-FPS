#pragma once

#include "Components/ActorComponent.h"
#include "HillsTavernSite.generated.h"

class ATemperateHillsWorld;
class AVillageTavernBard;
class AVillageTavernChef;
class AVillageTavernKeeper;
class AHillsTavernCookingStation;
class AColdSteelDoor;
class ABuildingDaylight;
class UHillsTavernAudioComponent;
class UTavernMirrorReflectionComponent;
class UPointLightComponent;
class USkyLightComponent;

/** Streamed House 02. The hall floor is at local Z=0.
 * +X runs along the ridge. The street door is at (0,-426), the bar faces it
 * from the +Y wall, and the oak tie beams cross the hall at Z=316. */
UCLASS()
class UHillsTavernSite : public UActorComponent
{
    GENERATED_BODY()
public:
    UHillsTavernSite();
    void Bind(ATemperateHillsWorld& WorldOwner);

    /** True on local client/PIE only when the local viewer eye is strictly inside the enclosed Tavern shell
     *  (behind the street wall, not on the porch/street) and fps.Tavern.SuppressExteriorShadowsIndoors != 0. */
    static bool IsLocalViewerStrictlyInsideTavern(const UWorld* World);

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;

private:
    struct FManagedLight
    {
        TWeakObjectPtr<UPointLightComponent> Light;
        uint8 Floor = 0; // 0=1F, 1=2F, 2=3F
        bool bWindowAnchor = false;
        bool bStairwell = false;
        bool b2FGuestRoom = false;
        bool bActive = true;
    };

    void Refresh();
    void ApplyIndoorPropPerf(AActor& Shell);
    void RebuildManagedLights();
    void UpdateFloorLightCulling();
    void UpdateIndoorSkyCaptureGate(bool bStrictlyInside);
    void RestorePausedSkyCapture();
    void UpdateKeeper(bool bRepaired);
    void UpdateBard(bool bRepaired);
    void UpdateChef(bool bRepaired);
    void UpdateCookingStation(bool bRepaired);
    void UpdateRoomDoors(bool bRepaired);
    bool RepairAreaOccupied() const;
    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AActor> Furnishings;
    TWeakObjectPtr<AVillageTavernKeeper> Keeper;
    TWeakObjectPtr<AVillageTavernBard> Bard;
    TWeakObjectPtr<AVillageTavernChef> Chef;
    TWeakObjectPtr<AHillsTavernCookingStation> CookingStation;
    TWeakObjectPtr<ABuildingDaylight> InteriorVision;
    TWeakObjectPtr<UHillsTavernAudioComponent> TavernAudio;
    TWeakObjectPtr<UTavernMirrorReflectionComponent> MirrorReflection;
    TWeakObjectPtr<USkyLightComponent> PausedRealTimeSkyLight;
    TArray<TWeakObjectPtr<AColdSteelDoor>> RoomDoors;
    TArray<FManagedLight> ManagedLights;
    int32 LastFurnishingsComponentCount = -1;
    double LastIndoorSkyRecaptureAt = -100.0;
    bool bShowingRepaired = false;
    bool bSkyCapturePausedByTavern = false;
    bool bPublishedStrictlyInside = false;
};
