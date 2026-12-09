#pragma once

#include "CoreMinimal.h"
#include "Widgets/SWidget.h"
#include "ColdSteelWorldMapData.h"
#include "ColdSteelDungeonMap.h"
#include "ColdSteelMapMarkers.h"

class APlayerController;

struct FColdSteelWorldMapSession
{
    FColdSteelMapMarkers Markers;
    FGuid SelectedMarker;
    bool bEditingMarker = false;
    TOptional<FColdSteelMapMarker> MarkerDraft;
    uint32 MarkerUIRevision = 0;
    FColdSteelMapSurfaceCache SurfaceCache;
    FColdSteelDungeonMap DungeonMap;

    // Tracks which dungeon (LayoutSerial, Pulse.Serial) golden contour pulse has already played across runs.
    uint32 PlayedScoutPulseLayout = MAX_uint32;
    uint32 PlayedScoutPulseSerial = 0;
    FString ScoutBannerTitle;
    FString ScoutBannerDetail;
};

TSharedRef<SWidget> MakeColdSteelWorldMap(APlayerController* Player,
    TSharedRef<FColdSteelWorldMapSession> Session, FSimpleDelegate Close);
