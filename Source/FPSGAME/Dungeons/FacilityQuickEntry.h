#pragma once

#include "CoreMinimal.h"

class AAuthoredDungeonGenerator;
class ACharacter;
class ADungeonRoomGate;
class UTransitLoadingSubsystem;

namespace FacilityQuickEntry
{
bool IsSelected(const AAuthoredDungeonGenerator* Generator);
bool WantsRegionalAssembly(const AAuthoredDungeonGenerator* Generator);

// Game-thread state for one generation. The async planner never touches these weak references.
struct FEntrance
{
    FBox Bounds{ForceInit};
    FVector Socket=FVector::ZeroVector;
    FVector Outward=FVector::ZeroVector;
    FVector2D Opening=FVector2D::ZeroVector;
    FName ConnectorPackage;
    TWeakObjectPtr<ADungeonRoomGate> Gate;
    TWeakObjectPtr<ACharacter> Occupant;
    FVector LastFloorLocation=FVector::ZeroVector;
    double NextAttempt=0.;
    double OpenedAt=0.;
    FName Status=TEXT("not_selected");
    bool bEnabled=false;
    bool bOpen=false;

    bool TryOpen(AAuthoredDungeonGenerator& Generator,UTransitLoadingSubsystem& Loading);
    bool Maintain(AAuthoredDungeonGenerator& Generator);
    void Close();
};
}
