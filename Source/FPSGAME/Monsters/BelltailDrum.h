#pragma once

#include "CoreMinimal.h"

namespace BelltailDrum
{
	inline constexpr int32 Count = 10;
	inline constexpr int32 First = 36;
	inline constexpr int32 Interval = 90;
	inline constexpr int32 HalfWindow = 15;
	inline constexpr int32 Travel = Interval - First - HalfWindow;
	inline constexpr double Duration = Count * Interval / 60.;
	inline constexpr double Cooldown = 45.;
	inline constexpr float BreakSeconds = 6.f;
	inline const FVector LocalPatch(258.25,-6.94,0);
	inline constexpr float StartRange = 900.f;
	inline constexpr float Range = 1200.f;
	inline constexpr float SeedRadius = 80.f;
	inline constexpr int32 Contact(int32 Index) { return First + Interval * Index; }
	static_assert(Contact(Count-1) + HalfWindow + Travel == 900 && Count <= 16);

	inline int32 WindowIndex(double Frame)
	{
		return FMath::FloorToInt((Frame - First + HalfWindow) / Interval);
	}

	inline int32 Streak(uint16 Mask, int32 Index)
	{
		int32 N = 0;
		while (Index >= 0 && N < 3 && (Mask & (1u << Index))) { ++N; --Index; }
		return N;
	}

	inline float WaveRadius(double FramesFromContact)
	{
		const float T = FMath::Clamp(float((FramesFromContact - HalfWindow) / Travel), 0.f, 1.f);
		return FMath::Lerp(SeedRadius, Range, T);
	}
}
