#include "CombatControlImmunity.h"
#include "../Monsters/LoadbearerLord.h"
#include "CombatStatusFormula.h"
#include "../Production/ProductionToolComponent.h"
#include "GameFramework/Actor.h"

bool CombatControl::IsImmune(const AActor* Target)
{
    if(!Target)return false;
    // Hard control is distinct from general status immunity: outside the
    // transformation, non-controlling statuses still use their normal rules.
    if(const auto* Bearer=Cast<ALoadbearerLord>(Target);Bearer && Bearer->ResistsStagger())return true;
    if(const auto* Status=Target->FindComponentByClass<UCombatStatusFormula>();Status&&Status->IsImmune())return true;
    const auto* Tool=Target->FindComponentByClass<UProductionToolComponent>();
    return Tool&&Tool->IsLeapControlImmune();
}
