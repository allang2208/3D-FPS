#include "CombatControlImmunity.h"
#include "../Monsters/LoadbearerLord.h"
#include "../Movement/StableRidingHorse.h"
#include "../NPC/VillageStablemasterMounted.h"
#include "CombatStatusFormula.h"
#include "../Production/ProductionToolComponent.h"
#include "GameFramework/Actor.h"

bool CombatControl::IsImmune(const AActor* Target)
{
    if(!Target)return false;
    // Immortal wilderness rescue NPC & quest horses must never be stunned, knocked back, or pushed off saddle.
    if(Target->IsA<AVillageStablemasterMounted>())return true;
    if(const auto* Horse=Cast<AStableRidingHorse>(Target); Horse && Horse->IsWildernessQuestHorse())return true;
    // Hard control is distinct from general status immunity: outside the
    // transformation, non-controlling statuses still use their normal rules.
    if(const auto* Bearer=Cast<ALoadbearerLord>(Target);Bearer && Bearer->ResistsStagger())return true;
    if(const auto* Status=Target->FindComponentByClass<UCombatStatusFormula>();Status&&Status->IsImmune())return true;
    const auto* Tool=Target->FindComponentByClass<UProductionToolComponent>();
    return Tool&&Tool->IsLeapControlImmune();
}
