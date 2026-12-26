#pragma once

#include "Animation/AnimNodeSpaceConversions.h"

class ABelltailSerpentLord;

/** Preserve the V3 wave in local space, curving its centreline along the travelled path. */
struct FBelltailTrail
{
	void Prepare(ABelltailSerpentLord& Snake, float Blend, float Dt);
	void Apply(FComponentSpacePoseContext& Output) const;
private:
	static constexpr int32 Count = 22;
	TArray<FVector> Path;
	TArray<int32> Indices;
	FVector Directions[Count-1]{};
	float Weight = 0.f;
	float FloorDelay = 0.f;
	double Heights[Count]{};
	FVector Sample(double Distance) const;
};
