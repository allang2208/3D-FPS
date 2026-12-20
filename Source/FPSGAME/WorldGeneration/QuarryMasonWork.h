#pragma once
#include "CoreMinimal.h"

// MasonBench_20261220: the approved 60 Hz clip, tool transforms and lowered banker share a single calibration.
namespace QuarryMason
{
    inline constexpr TCHAR Clip[] = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/WorkersR2/A_WF2_Bench_ChiselStone.A_WF2_Bench_ChiselStone");
    inline constexpr TCHAR HitSound[] = TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/WorkersR2/SW_QRY_MasonTap.SW_QRY_MasonTap");
    inline constexpr TCHAR Chip[] = TEXT("/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04.SM_QuarryChip04");
    inline constexpr float HitPhase = 22.f / 48.f;
    inline constexpr float Duration = 48.f / 60.f;
    inline constexpr int32 ChipCount = 5;
    inline constexpr float FragmentLife = .24f;
    inline const FVector StationLocal(-424.890738, -1078.960442, 186.665562);
    inline const FVector Stance(0., -83., 0.);
    inline const FVector CuttingEdge(5., -28., 78.2064);
    inline const FVector ChiselTip(0., 0., -12.1);
    inline const FVector ChiselCap(0., 0., 12.8);
    inline const FVector HammerFace(6.3, 0., 21.5);

    inline const FTransform HammerOnHand(
        FQuat(-.0894587449, -.1066127806, .6365320449, .7585893513).GetNormalized(),
        FVector(-8.77894822, 4.10956796, -2.73892579));
    inline const FTransform ChiselOnHand(
        FQuat(.9762960071, .2164396139, 0., 0.).GetNormalized(),
        FVector(9.57251914, -4.00404610, 1.09976909));

    // A hidden/sleeping mesh, a missed cycle or a server clock correction must not replay old strikes.
    inline bool CrossedStrike(float Last, float Now, double GapSeconds)
    {
        if (Last < 0.f || GapSeconds < 0. || GapSeconds > .30) return false;
        const float Advance = Now >= Last ? Now - Last : 1.f - Last + Now;
        const float Since = Now >= HitPhase ? Now - HitPhase : 1.f - HitPhase + Now;
        return Advance < .5f && Since < Advance && Since < .21f;
    }
}
