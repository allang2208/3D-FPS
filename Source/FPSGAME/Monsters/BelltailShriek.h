#pragma once

#include "CoreMinimal.h"
#include "BelltailV51Resonance.h"

namespace BelltailShriek
{
	// V5 aperture is derived from both animated jaws, including the inhale.
	inline constexpr int32 First = 34;
	inline constexpr int32 Last = 77;
	// Shared by authoritative attack prediction, pose sampling and local presentation.
	// One pulse per breath accent, no replicated projectiles or client hit timers.
	inline constexpr float Rate = .80f;
	inline constexpr float BaseReach = 640.f;
	inline constexpr float CrippleSeconds = 8.f;
	inline constexpr int32 LockFrame = 26;
	inline constexpr int32 Launch[] = {34,44,57,67};
	inline constexpr int32 Count = UE_ARRAY_COUNT(Launch);
	inline constexpr double CosHalfAngle = .8090169943749475; // 36 degrees
	inline constexpr double SinHalfAngle = .5877852522924731;
	inline constexpr float CmPerFrame = 48.f; // 23.04 m/s at 48 source frames per second
	inline constexpr int32 FlightFrames = 21;
	inline constexpr int32 End = Launch[Count-1]+FlightFrames;
	inline constexpr float Radius(float AgeFrames) { return 12.f+AgeFrames*CmPerFrame; }
	static_assert(Launch[0]==First && Launch[Count-1]<=Last);
	static_assert(Begin <= First && Begin + UE_ARRAY_COUNT(Aperture) > Last);
}
