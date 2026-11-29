#pragma once
#include "CoreMinimal.h"

class AActor;
class APawn;
class UWorld;

/** Shared ground-hugging straight-line navigation for Fire Tornado preview & moving actor. */
namespace FireTornadoPath
{
/** Resolve the ground spawn origin (~120 cm in front of caster) and horizontal forward axis. */
bool ResolveLaunchFrame(const APawn* Caster, float Radius, FVector& OutOrigin, FVector& OutForward, FString& OutFailure);

/** Re-validate a client-submitted launch frame on authority. */
bool ValidateLaunchFrame(const APawn* Caster, float Radius, FVector& InOutOrigin, FVector& InOutForward, FString& OutFailure);

/** Advance one step along Forward while hugging walkable ground; stops on solid walls, IceWalls, or steep cliffs. */
bool StepGround(UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB,
    const FVector& CurrentPos, const FVector& HorizontalForward, float StepDist, float Radius,
    FVector& OutNextPos, FVector& OutGroundNormal, AActor** OutBlocker = nullptr);

/** Walk StepGround in coarse increments to compute the exact wall/cliff-clipped preview corridor length. */
float MeasureCorridorLength(UWorld* World, const AActor* IgnoreA,
    const FVector& Origin, const FVector& HorizontalForward, float MaxDistance, float Radius);
}
