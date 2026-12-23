#pragma once
#include "../Skills/EnemyAttackDamage.h"
#include "LoadbearerPulseDamage.generated.h"

// Same ranged defenses as the original front. The accepted hit replaces
// the generic creature SAN event, without importing a howl's cripple.
UCLASS()
class FPSGAME_API ULoadbearerPulseDamage : public UEnemyRangedDamage
{
    GENERATED_BODY()
public:
    static constexpr float SanityLoss=5.f;
};
