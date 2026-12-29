#pragma once
#include "CoreMinimal.h"
#include "Engine/HitResult.h"

class AActor;
class ACharacter;
class UPrimitiveComponent;
class UWorld;

namespace MeleeSmallTargets
{
    // Presentation only. Sweep the metal along its real travel, independent of the skill's damage radius.
    bool BladeScenery(UWorld* World,AActor* Owner,const FVector& Start,const FVector& End,FHitResult& Hit);
    // Query assistance only: never changes aim, movement, pose or target selection state.
    inline constexpr float LowReachCM=120.f;
    inline constexpr float LowArcDegrees=60.f;
    inline constexpr float MaxFloorDifferenceCM=45.f;
    inline constexpr int32 MaxCoverCandidates=16;

    // A single nearest 3D point may be on the chest behind a higher muzzle.
    // Probe the original vertical slab without extending its horizontal range.
    bool ForwardSurface(UPrimitiveComponent* Body,const FVector& Origin,const FVector& Axis,
        float Radius,float HalfHeight,FVector& Point);

    TArray<FHitResult> QueryLowSector(UWorld* World,ACharacter* Owner,const FTransform& Aim,
        float Reach,const TSet<TWeakObjectPtr<AActor>>& AlreadyHit,
        bool bCleave=true,float ArcDegrees=LowArcDegrees,float MaxLowReachCM=LowReachCM);

    // Keeps the existing Pawn trace for ordinary targets. Pawn object queries also
    // see small hands whose movement capsules intentionally ignore the Pawn channel.
    bool QueryQuickContact(UWorld* World,ACharacter* Owner,const FTransform& Aim,
        const FVector& Start,float Reach,float Radius,FHitResult& OutHit,bool bAllowThornBell=false);

    // Same sweep and low-sector fallback as quick contact, but bodies do not stop a cleave.
    TArray<FHitResult> QueryQuickAreaContacts(UWorld* World,ACharacter* Owner,const FTransform& Aim,
        const FVector& Start,float Reach,float Radius);
    // For a blade probe which has already travelled forward, the low query
    // starts at the player and must use the original total reach exactly once.
    TArray<FHitResult> QueryQuickAreaContacts(UWorld* World,ACharacter* Owner,const FTransform& Aim,
        const FVector& Start,float Reach,float Radius,float LowTargetArcDegrees,float ReachFromOwner=0.f);
}
