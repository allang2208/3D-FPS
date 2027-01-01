#pragma once

#include "CoreMinimal.h"

class UDynamicMeshComponent;

namespace WatcherSlamGround
{
    // Walk from the feet to the wall-clamped contact XY without jumping to a prop or the next storey.
    void FindContact(UWorld* World, const AActor* Caster, const FVector& Feet, FVector& Contact, FVector& Normal);
    bool Project(UWorld* World, const AActor* Ignore, const FVector& Center, const FVector& Normal,
        float Radius, bool bImpact, UDynamicMeshComponent* Surface);
}
