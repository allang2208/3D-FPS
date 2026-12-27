#pragma once
#include "CoreMinimal.h"

struct FColdSteelItem;

/**
 * Tailoring workbench craft quality contract (mirrors ColdSteelForgeQuality / ColdSteelWoodQuality):
 *   - Material floor from chosen fabric tier: +0% .. +10% (MaxMaterialBonus = 0.10)
 *   - Dynamic skill bonus from chalk-line tracing match score (0..100): +0% .. +15% (MaxSkillBonus = 0.15)
 *   - Combined cap: +25% (x1.00 .. x1.25), stored authoritatively under `_tailoringQuality` on item Data.
 */
namespace ColdSteelTailoringQuality
{
    constexpr int32 Version = 1;
    constexpr double MaxMaterialBonus = 0.10;
    constexpr double MaxSkillBonus = 0.15;

    struct FRecord
    {
        int32 Version = 0;
        double Score = 0.0;
        double Precision = 0.0;
        double Coverage = 0.0;
        double MaterialBonus = 0.0;
        double SkillBonus = 0.0;
        double Multiplier = 1.0;
        int32 LiningDefense = 0;
        FString FabricId;
        FString FabricName;
        FString MetalId,LeatherId;
        FString Label;
    };

    FPSGAME_API double SkillBonus(double Score);
    FPSGAME_API double ComputeMultiplier(double MaterialBonus, double Score);
    FPSGAME_API FString Label(double Score);
    FPSGAME_API bool Read(const FColdSteelItem& Item, FRecord& OutRecord);
    FPSGAME_API double Multiplier(const FColdSteelItem& Item);
    /** Tailored backpacks (base defense 0) gain reinforced lining physical defense scaled by quality. */
    FPSGAME_API double BonusLiningDefense(const FColdSteelItem& Item);
    FPSGAME_API bool Apply(FColdSteelItem& Item, double Score, double Precision, double Coverage,
                           double MaterialBonus, FName FabricId, const FString& FabricName, int32 LiningDefense = 0,
                           FName Metal=NAME_None,FName Leather=NAME_None);
    FPSGAME_API void PreserveAuthoritative(TArray<FColdSteelItem>& Incoming, const TArray<FColdSteelItem>& Authority);
}
