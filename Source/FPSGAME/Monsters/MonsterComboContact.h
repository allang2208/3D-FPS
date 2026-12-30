#pragma once

#include "../Skills/EnemyAttackDamage.h"
#include "MonsterComboContact.generated.h"

// Intermediate contacts remain melee for defense, damage and hit feedback.
// Only the finishing hit requests the generic player knockback.
UCLASS()
class UMonsterComboContact : public UEnemyMeleeDamage
{
    GENERATED_BODY()
};
