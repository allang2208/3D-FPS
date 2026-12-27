#pragma once

#include "CoreMinimal.h"
#include "MonsterCombatTuning.h"

// Ranges are actor-centre centimetres. Only authored melee bases are scaled.
// Distances already travelled by the R6 rig are physical centimetres.
namespace MothStroke
{
	inline constexpr float Short = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::UnarmedMeleeRange);
	inline constexpr float Sweep = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::ToolMeleeRange);
	inline constexpr float Long = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange);
	inline constexpr float GustTravel = .30f;
	inline constexpr float SongTravel = .50f;
	inline constexpr float GustDodge = .18f;
	inline constexpr float FollowStep = 36.4f;
	inline constexpr float FirstStep = 18.f;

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
