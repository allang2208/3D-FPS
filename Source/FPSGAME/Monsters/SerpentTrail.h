#pragma once
#include "Animation/AnimNodeSpaceConversions.h"
#include "SerpentIron.h"

class AChestSerpentElite;
struct FSerpentTrail
{
    FSerpentIron Iron;
    TArray<FVector> History;
    TArray<int32> Indices;
    FVector Back;
    FVector Targets[20];
    double Heights[20]{};
    float Amplitude = 1.f;
    float Weight = 0.f;
    float ProbeDelay = 0.f;
    bool Moving = false;
    FVector Sample(double Distance) const;
    void Prepare(AChestSerpentElite& Snake, bool Walk, float Blend, float Dt);
    void Apply(FComponentSpacePoseContext& Output) const;
};

// Only serpents allocate a trail. Traces and actor reads stay on the game thread.
struct FSerpentSpaceConversion : FAnimNode_ConvertLocalToComponentSpace
{
    TUniquePtr<FSerpentTrail> Trail;
    virtual void EvaluateComponentSpace_AnyThread(FComponentSpacePoseContext& Output) override;
};
