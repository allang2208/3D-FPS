#pragma once
#include "CoreMinimal.h"

class AActor;
class APawn;
class UWorld;

/** Shared player-plane straight-line navigation for Fire Tornado preview & moving actor. */
namespace FireTornadoPath
{
/** Resolve the player-plane spawn origin (~125 cm in front of caster at feet Z) and horizontal forward axis. */
bool ResolveLaunchFrame(const APawn* Caster, float Radius, FVector& OutOrigin, FVector& OutForward, FString& OutFailure);

/** Re-validate a client-submitted launch frame on authority. */
bool ValidateLaunchFrame(const APawn* Caster, float Radius, FVector& InOutOrigin, FVector& InOutForward, FString& OutFailure);

/** Advance one step along Forward on the launch horizontal plane; stops before solid walls, IceWalls, or steep terrain rising into the vortex core.
 *  When blocked, OutNextPos holds the safe contact position along the step so the tornado can linger flush against the obstacle. */
bool StepPlane(UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB,
    const FVector& CurrentPos, const FVector& HorizontalForward, float StepDist, float Radius,
    FVector& OutNextPos, AActor** OutBlocker = nullptr);

/** Sweep along the player plane to compute the exact obstacle-clipped preview corridor length and whether an obstacle terminates forward travel. */
float MeasureCorridorLength(UWorld* World, const AActor* IgnoreA,
    const FVector& Origin, const FVector& HorizontalForward, float MaxDistance, float Radius,
    bool* OutBlocked = nullptr);
}
