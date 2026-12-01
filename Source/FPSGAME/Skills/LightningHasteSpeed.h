#pragma once
#include "CoreMinimal.h"
class AActor;
namespace LightningHaste
{
    FPSGAME_API float ActionSpeed(const AActor* Actor);
    FPSGAME_API float MoveSpeed(const AActor* Actor);
    FPSGAME_API float DodgeDistanceBonusCM(const AActor* Actor);
    FPSGAME_API float StaminaCostMultiplier(const AActor* Actor);
    FPSGAME_API float StaminaRegenMultiplier(const AActor* Actor);
    FPSGAME_API float CritChanceBonus(const AActor* Actor);
    FPSGAME_API float CritDamageBonus(const AActor* Actor);
}
