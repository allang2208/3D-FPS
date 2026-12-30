#pragma once

#include "Animation/AnimNodeSpaceConversions.h"

class ABelltailSerpentLord;
enum class EBelltailMove : uint8;

/** V5: heading anticipation, grounded path following and delayed rigid hammer. */
struct FBelltailTrail
{
	void Prepare(ABelltailSerpentLord& Snake, float Dt);
	void Apply(FComponentSpacePoseContext& Output);
private:
	void ApplyPath(FComponentSpacePoseContext& Output) const;
	void PrepareTransition(ABelltailSerpentLord& Snake, float Dt);
	// Keep the last two local samples before live course and floor corrections. No actor
	// or component access is needed while the animation worker evaluates it.
	struct FJoint
	{
		FTransform Older, Last, Source, Sample;
		FVector Spin = FVector::ZeroVector, Drift = FVector::ZeroVector;
		float Rear = 0.f;
		float Neck = 0.f;
	};
	TArray<FJoint> Joints;
	uint16 BoneSerial = 0, SampleSerial = 0, EvaluatedSerial = 0;
	EBelltailMove Move{}, PreviousMove{};
	double Stamp = 0., EvaluatedAt = -1., LastPathAt = -1.;
	float Age = 0.f, StartAge = 0.f, PriorDt = 0.f;
	float FrontTime = 0.f, RearTime = 0.f;
	double Heading = 0., Look = 0., Bank = 0., Follow = 0.;
	float PathInfluence = 0.f;
	TArray<int32> Cervical;
	TArray<FVector> Support;
	bool bValidPose = false;
	static constexpr int32 Count = 22;
	TArray<FVector> Path;
	TArray<int32> Indices;
	FVector Directions[Count-1]{}; // smoothed world headings, never parent-space rotations
	double Steering[Count-1]{};
	double Bend[Count-1]{};
	float Weight = 0.f;
	bool bHeavyExtended = false;
	float FloorDelay = 0.f;
	double Heights[Count]{}, Ground[Count]{};
	FVector Sample(double Distance) const;
};
