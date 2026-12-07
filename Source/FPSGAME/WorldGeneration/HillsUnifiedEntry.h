#pragma once
#include "Math/Vector.h"

class UObject;
class UPrimitiveComponent;
class ATemperateHillsWorld;
namespace HillsUnifiedEntry
{
    // Callers select the destination or forest world. The portal also calls this from the hub.
    bool IsEnabled(const UObject* Context);
    bool IsFirstViewReady(const UPrimitiveComponent* Component);
    FVector ViewAhead(const ATemperateHillsWorld& Hills);
}
