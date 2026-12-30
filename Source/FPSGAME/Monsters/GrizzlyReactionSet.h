#pragma once

#include "CoreMinimal.h"
#include "QuadrupedAnimationTemplate.h"
#include "GrizzlyReactionSet.generated.h"

/** Explicit opt-in for the bear's matched reaction poses. No AI, damage or movement decisions. */
UCLASS(BlueprintType)
class FPSGAME_API UGrizzlyReactionSet final : public UQuadrupedAnimationSet
{
    GENERATED_BODY()
public:
    // Called on local playback requests only. StartSeconds is on the destination clip clock.
    void MatchPose(FName From, float Seconds, FName& To, float& StartSeconds, float& MinBlend) const;
    FName RecoveryFor(FName From) const;
    bool IsRecovering(FName From) const;
};
