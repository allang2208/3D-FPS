// Source/FPSGAME/Monsters/MonsterAwareness.cpp
// Host SHA-256 (UTF-8, LF) aa173194cd4c6dc7ea7e6f1230faa75fdb4d843361d006c7509977adc33a86ec

// L3
#include "MagicCrystalConstructBoss.h"

// L62-66
    const FVector Eyes = GetPawn()->GetPawnViewLocation();
    if (!RangedAttackQuery::LineTraceTest(GetWorld(),GetPawn(),Eyes,Player->GetActorLocation(),ECC_Visibility,Query)) return true;
    if (const auto* Boss = Cast<AMagicCrystalConstructBoss>(Player); Boss && GetPawn()->ActorHasTag(TEXT("PlayerAlly")))
        return !RangedAttackQuery::LineTraceTest(GetWorld(),GetPawn(),Eyes,Boss->GetCoreWorldCenter(),ECC_Visibility,Query);
    return false;
