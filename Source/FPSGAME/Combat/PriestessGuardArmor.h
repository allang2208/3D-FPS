#pragma once
#include "../UI/ColdSteelStatusModel.h"

namespace PriestessGuardArmor
{
inline constexpr double DefensePercent = 15.;
inline constexpr double DebuffReductionPercent = 20.;
inline int32 Pieces(const UColdSteelStatusModel& Model)
{
    // Only gameplay slots count. A duplicate, a skin or a mismatched saved slot cannot stand in for a missing piece.
    const auto Wears = [&Model](int32 Slot, const TCHAR* Id)
    {
        const auto* Piece = Model.Equipped(Slot);
        return Piece && Piece->Definition == Id;
    };
    return Wears(1, TEXT("ue_priestess_guard_helmet")) + Wears(7, TEXT("ue_priestess_guard_cuirass"))
        + Wears(15, TEXT("ue_priestess_guard_legs")) + Wears(3, TEXT("ue_priestess_guard_gauntlets"))
        + Wears(13, TEXT("ue_priestess_guard_boots"));
}
}
