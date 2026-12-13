#include "HolyLightTargets.h"
#include "../Monsters/MonsterTraits.h"
#include "../Monsters/UnknownHumanoid.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/HandBrainMonster.h"
#include "../Monsters/WolfMonster.h"
#include "../Monsters/PoisonMaggotMonster.h"

namespace
{
    bool Vitals(AActor* Target,float*& Health,float& Maximum)
    {
        if(!IsValid(Target)||Target->IsActorBeingDestroyed())return false;
        if(auto* C=Target->FindComponentByClass<UFPSCombatHealthComponent>()){Health=&C->Health;Maximum=C->MaxHealth;return true;}
        if(auto* C=Cast<AUnknownHumanoid>(Target)){Health=&C->Health;Maximum=C->MaxHealth;return true;}
        if(auto* C=Cast<ANurseZombie>(Target)){Health=&C->Health;Maximum=C->MaxHealth;return true;}
        if(auto* C=Cast<AHandBrainMonster>(Target)){Health=&C->Health;Maximum=C->MaxHealth;return true;}
        if(auto* C=Cast<AWolfMonster>(Target)){Health=&C->Health;Maximum=C->MaxHealth;return true;}
        if(auto* C=Cast<APoisonMaggotMonster>(Target)){Health=&C->Health;Maximum=C->MaxHealth;return true;}
        return false;
    }
}
bool HolyLightTargets::IsFriendly(const AActor* Target)
{
    return IsValid(Target)&&(Target->IsA<AFPSGAMECharacter>()||Target->ActorHasTag(TEXT("Friendly"))||Target->ActorHasTag(TEXT("Player"))||Target->ActorHasTag(TEXT("Companion")));
}
bool HolyLightTargets::IsAlive(AActor* Target)
{
    if(!IsValid(Target)||Target->IsActorBeingDestroyed()||Target->ActorHasTag(TEXT("DefenseStructure")))return false;
    const auto* C=Target->FindComponentByClass<UMonsterCombatComponent>();
    if(C)
    {
        if(C->IsDead())return false;
        float H=0.f,Max=0.f;FText Name;
        if(C->GetVitals(H,Max,Name))return H>0.f;
        return true;
    }
    float* Health=nullptr,Maximum=0;
    return Vitals(Target,Health,Maximum)&&*Health>0;
}
bool HolyLightTargets::IsZombie(const AActor* Target)
{
    // 2026-12-13 词条统一口径：严格依据 MonsterTraits 判定僵尸词条（矿洞/城镇/设施全量一致）。
    return MonsterTraits::IsZombie(Target);
}
float HolyLightTargets::Heal(AActor* Target,float Amount)
{
    if(Amount<=0||!IsAlive(Target))return 0;
    float* Health=nullptr,Maximum=0;if(!Vitals(Target,Health,Maximum))return 0;
    const float Before=*Health;*Health=FMath::Min(Maximum,Before+Amount);return FMath::Max(0.f,*Health-Before);
}
float HolyLightTargets::CurrentHealth(AActor* Target)
{
    float* Health=nullptr,Maximum=0;
    if(Vitals(Target,Health,Maximum))return FMath::Max(0.f,*Health);
    if(IsValid(Target))if(const auto* C=Target->FindComponentByClass<UMonsterCombatComponent>())
    {float H=0.f,M=0.f;FText N;if(C->GetVitals(H,M,N))return FMath::Max(0.f,H);}
    return 0.f;
}
float HolyLightTargets::MaximumHealth(AActor* Target)
{
    float* Health=nullptr,Maximum=0;
    if(Vitals(Target,Health,Maximum))return Maximum;
    if(IsValid(Target))if(const auto* C=Target->FindComponentByClass<UMonsterCombatComponent>())
    {float H=0.f,M=0.f;FText N;if(C->GetVitals(H,M,N))return FMath::Max(0.f,M);}
    return 0.f;
}
