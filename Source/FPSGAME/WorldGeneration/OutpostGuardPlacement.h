#pragma once
#include "CoreMinimal.h"

class ACharacter;
class ATemperateHillsWorld;
class UWorld;
class AActor;

namespace OutpostGuardPlacement
{
    // Check the full track including a stopping margin. Character contacts
    // remain the responsibility of the original swept combat hit logic.
    bool HasChargeLane(UWorld& World, const FVector& Feet, const FVector& Direction,
        double Distance, bool bArmed, const AActor* Ignored = nullptr);

    // Ground is an authored XY anchor; the actual floor and standing height
    // always come from the live scene and this species' default capsule.
    bool Find(ATemperateHillsWorld& Hills, const ACharacter& Defaults, FVector Ground, float Yaw,
        FVector& Center, bool bLake, double MaxDeviation);
}
