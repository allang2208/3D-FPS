#pragma once
#include "CoreMinimal.h"
#include "LightningDamage.h"
#include "ThunderJudgmentDamage.generated.h"

/** Ultimate storm magic damage; inherits ULightningDamage so CombatFormulaRuntime applies magic & Electrified multipliers. */
UCLASS()
class FPSGAME_API UThunderJudgmentDamage : public ULightningDamage
{
    GENERATED_BODY()
};
