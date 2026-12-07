#pragma once

#include "Templates/SharedPointer.h"

class ATemperateHillsWorld;
class ULevelStreaming;

namespace ForestVillageEntryVista
{
    struct FState;
    // Called after the settlement is sited, until the real streamed village is shown.
    void Pump(ATemperateHillsWorld& Hills,TSharedPtr<FState>& State,ULevelStreaming* Village);
    void Release(TSharedPtr<FState>& State);
}
