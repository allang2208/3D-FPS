#pragma once

#include "CoreMinimal.h"

class AFPSGAMECharacter;
class AActor;

namespace RedRidgeFireball
{
    void ExplodeAtDeath(AFPSGAMECharacter& Shooter, const FVector& Location, AActor* Victim);
}
