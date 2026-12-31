#pragma once

#include "CoreMinimal.h"
#include "MonsterCombatTuning.h"

// Ranges are actor-centre centimetres calibrated for the 3x giant CrimsonAntlerMoth
// (wingspan 570.3 cm, body length 217.0 cm, mesh height 351.4 cm) and doubled low-altitude
// flight clearance (+60 cm world lift on top of 3x scale -> FlyForward clearance ~96..142 cm).
namespace MothStroke
{
	// Unified giant-moth physical proportions & animation cadence
	inline constexpr float BodyScale = 3.0f;
	inline constexpr float MeshFloorLocalZ = -58.3f;
	inline constexpr float CapsuleRadius = 62.f;
	inline constexpr float CapsuleHalfHeight = 148.f;
	// Relative mesh Z seating mesh-local Z=-58.3 at actor floor -(148 + 2.2) = -150.2 cm when grounded.
	inline constexpr float MeshBaseRelativeZ = -(CapsuleHalfHeight + 2.2f) - MeshFloorLocalZ * BodyScale; // +24.7 cm
	// Extra mesh-local Z lift while airborne (20 cm * 3.0 scale = +60 cm world lift -> 2x scaled FlyForward ground clearance).
	inline constexpr float AirborneHoverLiftMeshCm = 20.f;
	inline constexpr float AirborneHoverLiftWorldCm = AirborneHoverLiftMeshCm * BodyScale; // 60.0 cm
	inline constexpr float ActionPlayRate = 0.82f;        // weighty 5.7 m giant attack / knockdown / death cadence
	inline constexpr float ControlReactPlayRate = 0.85f;  // hit / stun reaction cadence
	inline constexpr float LocomotionWingRateScale = 0.68f; // allometric giant wingbeat frequency

	// 3x body-matched combat reach bases (actor-centre cm; satisfy zero-air-whiff invariants across 15..240 Hz)
	inline constexpr float Short = 450.f;
	inline constexpr float Sweep = 480.f;
	inline constexpr float Long = 460.f;
	inline constexpr float GustTravel = .36f;
	inline constexpr float SongTravel = .58f;
	inline constexpr float GustDodge = .18f;
	inline constexpr float FollowStep = 85.f;
	inline constexpr float FirstStep = 45.f;

	struct FStroke
	{
		float Start, End, Length;
		float At(float Age) const {return Length*FMath::SmoothStep(Start,End,Age);}

		// Find the first reachable point on the actual damage interval. Using the
		// full target distance / top speed predicts well beyond the end of a rake.
		float LeadTime(float Age, float Open, float Close, float Reach, FVector Delta, FVector Velocity) const
		{
			Delta.Z = Velocity.Z = 0.;
			const float Already = At(Age);
			const auto InReach = [&](float Time)
			{
				const double R = Reach + At(Time) - Already;
				return (Delta + Velocity*(Time-Age)).SizeSquared() <= R*R;
			};
			float Lo = FMath::Max(Age,Open);
			if (Lo>=Close || InReach(Lo)) return Lo-Age;
			// Bracket before bisecting. A crossing target may have left reach by Close.
			for (int I=1;I<=8;++I)
			{
				float Hi=FMath::Lerp(FMath::Max(Age,Open),Close,I/8.f);
				if (InReach(Hi))
				{
					for(int J=0;J<7;++J)
					{
						const float Mid=(Lo+Hi)*.5f;
						if(InReach(Mid)) Hi=Mid; else Lo=Mid;
					}
					return Hi-Age;
				}
				Lo=Hi;
			}
			return Close-Age;
		}
	};
	inline FStroke Ram(float Speed){ return {.36f,.52f,Speed*.16f}; }
	inline FStroke Dive(float Speed){ return {.40f,.73f,Speed*.28f}; }
	inline constexpr FStroke Left{.26f,.39f,FirstStep};
	inline constexpr FStroke Right{.59f,.79f,FollowStep};
}
