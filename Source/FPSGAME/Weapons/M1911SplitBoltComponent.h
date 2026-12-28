#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/NetSerialization.h"
#include "M1911SplitBoltComponent.generated.h"

/** Lightweight zero-tick replicated relay for M1911 Split-Bolt blue curved homing trails.
 *  Server simulates the real curved trajectory; this component mirrors compact waypoints to all clients. */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UM1911SplitBoltComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UM1911SplitBoltComponent();

    int32 AllocateTrailId() { return ++NextTrailId; }

    /** Server-only per-shot dedup: returns true on the first valid target hit for (InstanceId, FireSequence). */
    bool TryClaimOnHitRollAuthority(const FString& InstanceId, uint32 FireSequence);

    void NotifyLaunchAuthority(int32 TrailId, const FVector& Muzzle, const FVector& Direction);
    void NotifyArcCompletedAuthority(int32 TrailId, const TArray<FVector>& RawPoints,
        const FVector& ImpactNormal, bool bHitTarget, float FlightSpeedCM);

private:
    UFUNCTION(NetMulticast, Unreliable)
    void MulticastSplitBoltLaunch(int32 TrailId, FVector_NetQuantize10 Muzzle, FVector_NetQuantizeNormal Direction);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastSplitBoltArc(int32 TrailId, const TArray<FVector_NetQuantize10>& Points,
        FVector_NetQuantizeNormal ImpactNormal, bool bHitTarget, float FlightSpeedCM);

    int32 NextTrailId = 0;
    TArray<TPair<FString, uint32>> ClaimedHitRolls;
    int32 NextClaimedSlot = 0;
};
