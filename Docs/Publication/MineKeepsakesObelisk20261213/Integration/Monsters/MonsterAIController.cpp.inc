// Source/FPSGAME/Monsters/MonsterAIController.cpp
// Host SHA-256 (UTF-8, LF) cae004fdce533947d4eab81f5be68c7157e6056dda370ef96211180cbd6abe6c

// L29-31
#include "BlueCrystalKnight.h"
#include "ScorchedFireMage.h"
#include "MagicCrystalConstructBoss.h"

// L81-91
 const auto* TargetPawn=Cast<APawn>(&Other);
 const bool bSelfPlayerAlly=GetPawn()&&GetPawn()->ActorHasTag(TEXT("PlayerAlly"));
 if(bSelfPlayerAlly)
 {
  if(!TargetPawn||TargetPawn->IsPlayerControlled()||Other.ActorHasTag(TEXT("Friendly")))return ETeamAttitude::Friendly;
  return TargetPawn->FindComponentByClass<UMonsterCombatComponent>()?ETeamAttitude::Hostile:ETeamAttitude::Friendly;
 }
 // Hostile monsters & Bosses actively duel friendly player-ally combat partners (e.g. Allied Anna)!
 if(TargetPawn && Other.ActorHasTag(TEXT("PlayerAlly")))return ETeamAttitude::Hostile;
 // Native sight keeps artisan sources subscribed across knockdown and rescue.
 // Live status is checked when acquiring, retaining or damaging a target.

// L105-135
// The keepsake companions have exactly one assignment. Keep it on the pawn
// across controller replacement, and never substitute the player or the adds.
static bool GetKeepsakeAssignment(const APawn* Unit, APawn*& Assigned)
{
 if(!Unit || !Unit->ActorHasTag(TEXT("PlayerAlly")))return false;
 if(const auto* Mage=Cast<AScorchedFireMage>(Unit); Mage && Mage->IsBookAlly())
 {
  Assigned=Mage->GetBookAllyTarget();
  return true;
 }
 if(const auto* Knight=Cast<ABlueCrystalKnight>(Unit); Knight && Knight->IsPlayerAlly())
 {
  Assigned=Knight->GetAllyBossTarget();
  return true;
 }
 return false;
}

bool AMonsterAIController::IsCombatOpponent(const APawn* Candidate) const
{
 if(GetPawn()&&GetPawn()->ActorHasTag(TEXT("PlayerAlly")))
 {
  if(!IsValid(Candidate)||!Candidate->HasActorBegunPlay()||Candidate==GetPawn()||Candidate->IsPlayerControlled()||Candidate->ActorHasTag(TEXT("Friendly")))
   return false;
  APawn* Assigned=nullptr;
  if(GetKeepsakeAssignment(GetPawn(),Assigned) && Assigned!=Candidate)return false;
  const auto* MC=Candidate->FindComponentByClass<UMonsterCombatComponent>();
  return MC&&!MC->IsDead();
 }
 return MonsterTargeting::IsLivingOpponent(Candidate)&&(Candidate->IsPlayerControlled()||MonsterTargeting::IsActivePlayerAlly(Candidate)||CanHuntArtisans());
}

// L246-253
 const bool bSelfAlly=GetPawn()&&GetPawn()->ActorHasTag(TEXT("PlayerAlly"));
 EncounterTarget=IsCombatOpponent(P)&&(P->IsPlayerControlled()||bSelfAlly||MonsterTargeting::IsActivePlayerAlly(P))?P:nullptr;
 bEncounterOwnsTarget=EncounterTarget.IsValid();
 UpdateKnowledge();
}
void AMonsterAIController::UpdateKnowledge()
{
 RefreshKnowledge(nullptr);

// L304-306
 APawn* Assigned=nullptr;
 const bool ConstructAlly=GetKeepsakeAssignment(GetPawn(),Assigned);
 if(!TacticalHumanoid&&!ConstructAlly)B->SetValueAsBool(TEXT("Hold"),Disabled||Busy||ReactingToHit);

// L320-345
 if(ConstructAlly)
 {
  if(Disabled || !IsCombatOpponent(Assigned))
  {
   // The construct died, or the ally is being suspended. A general search
   // here could select a spider in the interval before the victory fade.
   KnownTarget.Reset();EncounterTarget.Reset();PendingDamageTarget.Reset();
   bConfirmedTarget=bReturning=bAwaitingReplacement=bEncounterOwnsTarget=bPendingGroupAlert=false;
   C->SetTarget(nullptr);
   B->SetValueAsBool(TEXT("Hold"),true);
   B->SetValueAsBool(TEXT("CanAttack"),false);
   B->SetValueAsBool(TEXT("Returning"),false);
   B->SetValueAsBool(TEXT("Visible"),false);
   B->SetValueAsBool(TEXT("HasTarget"),false);
   B->ClearValue(TEXT("Target"));
   return;
  }
  EncounterTarget=Assigned;
  bEncounterOwnsTarget=true;
  bAwaitingReplacement=false;
  if(KnownTarget.Get()!=Assigned || !bConfirmedTarget)DiscoverPlayer(Assigned,false);
 }
 else if(!IsCombatOpponent(EncounterTarget.Get()))EncounterTarget.Reset();
 // Publish Hold only after the victory/suspension guard, so a finished ally
 // never briefly re-enters pursuit when the knowledge service runs again.
 if(ConstructAlly&&!TacticalHumanoid)B->SetValueAsBool(TEXT("Hold"),Disabled||Busy||ReactingToHit);

// L356
    !ConstructAlly && !Disabled && !ReactingToHit)

// L458
 if(!ConstructAlly&&!Disabled&&!ReactingToHit&&!Busy&&bConfirmedTarget&&!bReturning)

// L488
 if(!ConstructAlly && TacticalHumanoid && Valid && bConfirmedTarget && !bReturning && !Disabled && !ReactingToHit)

// L514
 if(ConstructAlly||NightRaidObjective.IsValid()||(Valid&&FeralPursuit))bReturning=false;
