#include "MonsterBTNodes.h"
#include "MonsterAIContract.h"
#include "PriestessGuardLord.h"
#include "BriarHoodShotgunMonster.h"
#include "ChestSerpentElite.h"
#include "AbyssalChoirMatriarch.h"
#include "UnknownHumanoid.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "../Dungeons/FacilityHallEncounter.h"
#include "NightWardenMonster.h"
#include "HeQueMonster.h"
#include "HeQueArenaNavigation.h"
#include "MantisM27Monster.h"
#include "Mutant3.h"
#include "WolfMonster.h"
#include "ForestWolfMonster.h"
#include "BellowSacLobber.h"
#include "M10Mawcrawler.h"
#include "HangingBellM09.h"
#include "LurkerM08Monster.h"
#include "VortexCofferM25.h"
#include "MinerZombie.h"
#include "LanternMinerZombie.h"
#include "DemolisherMinerZombie.h"
#include "BlueCrystalOreSpider.h"
#include "BlueCrystalResearcher.h"
#include "BlueCrystalKnight.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "BehaviorTree/BehaviorTreeComponent.h"
#include "BehaviorTree/BlackboardComponent.h"
namespace
{
struct FScopedMonsterBTExecution
{
 AMonsterAIController* AI=nullptr;
 explicit FScopedMonsterBTExecution(AMonsterAIController* InAI):AI(InAI){if(AI)AI->EnterBTNodeExecution();}
 ~FScopedMonsterBTExecution(){if(AI)AI->ExitBTNodeExecution();}
};
}
UBTTask_MonsterAction::UBTTask_MonsterAction(){bCreateNodeInstance=true;bNotifyTick=true;}
EBTNodeResult::Type UBTTask_MonsterAction::ExecuteTask(UBehaviorTreeComponent& Owner,uint8* Memory)
{
 TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_TaskExecute);
 Elapsed=0;auto* AI=Cast<AMonsterAIController>(Owner.GetAIOwner());if(!AI||!AI->Combat())return EBTNodeResult::Failed;
 FScopedMonsterBTExecution BTGuard(AI);
 if(AI->Combat()->IsDead())
 {
  AI->StopWander();AI->StopMovement();
  AI->RequestStopLogicSafe(TEXT("Dead"));
  return Action==EMonsterAction::Hold?EBTNodeResult::InProgress:EBTNodeResult::Failed;
 }
 AI->ActiveAction=NodeName;
 if(Action!=EMonsterAction::Idle)AI->StopWander();
 if(Action==EMonsterAction::Hold)if(auto* M09=Cast<AHangingBellM09>(AI->GetPawn()))M09->StopCeiling();
 if(Action==EMonsterAction::Hold||Action==EMonsterAction::Attack)
  if(auto* M08=Cast<ALurkerM08Monster>(AI->GetPawn()))M08->StopSurfaceNavigation();
 if(Action==EMonsterAction::Attack)
 {
  // M27, Choir, melee Unknown and ForestWolf recheck a moving target at execution time.
  // Their accepted attack owns stopping movement; a stale CanAttack fact must not brake a failed swing.
  const auto* Unknown=Cast<AUnknownHumanoid>(AI->GetPawn());
  const auto* Contract=Cast<IMonsterAIContract>(AI->GetPawn());
  const bool bKeepPathOnAttack=(Contract && Contract->KeepPathOnMonsterAttackHandoff())
   || (AI->GetPawn() && AI->GetPawn()->ActorHasTag(TEXT("ForestWolf")));
  if(!Cast<AMantisM27Monster>(AI->GetPawn()) && !Cast<AAbyssalChoirMatriarch>(AI->GetPawn()) && !(Unknown && !Unknown->IsRanged()) && !bKeepPathOnAttack)AI->StopMovement();
  return AI->Combat()->TryAttack(Cast<APawn>(Owner.GetBlackboardComponent()->GetValueAsObject(TEXT("Target"))))?EBTNodeResult::Succeeded:EBTNodeResult::Failed;
 }
 if(Action==EMonsterAction::Hold)
 {
  const auto* Contract=Cast<IMonsterAIContract>(AI->GetPawn());
  if(!Contract || !Contract->OwnsMonsterObjectivePath())AI->StopMovement();
 }
 if(Action==EMonsterAction::Idle)AI->TickWander();
 return EBTNodeResult::InProgress;
}
void UBTTask_MonsterAction::TickTask(UBehaviorTreeComponent& Owner,uint8* Memory,float Dt)
{
 TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_TaskTick);
 auto* AI=Cast<AMonsterAIController>(Owner.GetAIOwner());if(!AI||!AI->Combat()){FinishLatentTask(Owner,EBTNodeResult::Failed);return;}
 FScopedMonsterBTExecution BTGuard(AI);
 if(AI->Combat()->IsDead())
 {
  AI->StopWander();AI->StopMovement();
  AI->RequestStopLogicSafe(TEXT("Dead"));
  if(Action!=EMonsterAction::Hold)FinishLatentTask(Owner,EBTNodeResult::Aborted);
  return;
 }
 Elapsed+=Dt;auto* C=AI->Combat();auto* B=Owner.GetBlackboardComponent();
 if(Action==EMonsterAction::Idle)
 {
  AI->TickWander();
  // Blackboard decorators abort this persistent task on detection/control.
  // Retain the destination and animation phase across the entire stroll.
  return;
 }
 if(Action==EMonsterAction::Pursue||Action==EMonsterAction::Return)
 {
  // A perception callback can flip the blackboard before the observer abort
  // runs. Never reissue a stale move in that gap, even for surface hunters.
  if((Action==EMonsterAction::Return)!=B->GetValueAsBool(TEXT("Returning")))
  {FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;}
  auto* Unknown=Cast<AUnknownHumanoid>(AI->GetPawn());
  auto* UnknownTarget=Unknown && B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
  const bool MovingAction=Action==EMonsterAction::Pursue && Unknown && !B->GetValueAsBool(TEXT("Returning"))
   && Unknown->CanPursueDuringAction(Cast<APawn>(B->GetValueAsObject(TEXT("Target"))),UnknownTarget!=nullptr);
  if((C->IsBusy()&&!MovingAction)||!AI->bDecisionEnabled||!AI->GetPawn()->IsActorTickEnabled())
  {AI->StopMovement();FinishLatentTask(Owner,EBTNodeResult::Aborted);return;}
  const bool Returning=Action==EMonsterAction::Return;FVector Dest=B->GetValueAsVector(Returning?TEXT("Home"):TEXT("LastKnown"));
  if(Unknown && !Returning)
  {
   if(Unknown->UsesMobileCombatTask())
   {
    // Set the current travel/sprint intent before deciding whether this is a
    // walking shot or a dash to safety. Never stop a valid path just to fire.
    Unknown->Pursue(*AI,UnknownTarget,Dest);
    APawn* Candidate=UnknownTarget?UnknownTarget:Unknown->CanActOutOfSight()?
     Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
    if(Elapsed>=.1f)
    {
     Elapsed=0;
     if(Candidate&&!Unknown->Busy()&&C->TryAttack(Candidate) &&
        !Unknown->CanPursueDuringAction(Candidate,UnknownTarget!=nullptr))AI->StopMovement();
    }
    return;
   }
   // A short weapon can enter reach between perception-service ticks. Use the same
   // authority attack entry here; its live range, sight and action gates still apply.
   if(UnknownTarget && !Unknown->IsRanged() && !Unknown->Busy())C->TryAttack(UnknownTarget);
   Unknown->Pursue(*AI,UnknownTarget,Dest);
   if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
   return;
  }
  if(auto* BriarSG=Cast<ABriarHoodShotgunMonster>(AI->GetPawn()); BriarSG && !Returning)
  {
   APawn* Visible=B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   BriarSG->NavigateCombat(*AI,Visible,Dest,Dt);
   if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
   return;
  }
  if(auto* Lobber=Cast<ABellowSacLobber>(AI->GetPawn());Lobber&&!Returning)
  {
   APawn* Visible=B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   Lobber->NavigateCombat(AI,Visible,Dest);
   if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
   return;
  }
  if(auto* M27=Cast<AMantisM27Monster>(AI->GetPawn());M27&&M27->bCloaked&&!M27->IsCloakRecoveryReady()&&!Returning)
  {
   M27->NavigateWhileCloaked(AI,Dest);
   if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
   return;
  }
  if(auto* M09=Cast<AHangingBellM09>(AI->GetPawn()))
  {
   M09->NavigateCeiling(Dest,Returning);
   if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
   return;
  }
  if(auto* M08=Cast<ALurkerM08Monster>(AI->GetPawn()))
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   M08->NavigateSurface(Dest,Returning,Victim);
   if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
   return;
  }
  const FVector Feet=AI->GetPawn()->GetNavAgentLocation();
  const bool SameLevel=FMath::Abs(Dest.Z-Feet.Z)<=50.f;
  float Stop=Returning?55.f:(B->GetValueAsBool(TEXT("Visible"))&&SameLevel?C->StopRange():40.f);
  // Siege goals are already projected onto a stand-off point outside the wall.
  // Adding the melee stopping range again leaves the attacker out of reach.
  if(!Returning&&Cast<AVillageDefenseSection>(B->GetValueAsObject(TEXT("Target"))))Stop=15.f;
  // Only ordinary welcome-hall staff opt in. Attack eligibility, special-species
  // movement and pursuit of unseen targets continue through their existing paths.
  if(!Returning&&B->GetValueAsBool(TEXT("Visible"))&&SameLevel)
   if(auto* Hall=Cast<AFacilityHallEncounter>(AI->GetPawn()->GetOwner()))
    Hall->GetStaffPursuitGoal(Cast<ACharacter>(AI->GetPawn()),
     Cast<APawn>(B->GetValueAsObject(TEXT("Target"))),C->StopRange(),Dest,Stop);
  if(auto* HeQue=Cast<AHeQueMonster>(AI->GetPawn());HeQue&&!Returning&&B->GetValueAsBool(TEXT("Visible")))
  {
   APawn* Victim=Cast<APawn>(B->GetValueAsObject(TEXT("Target")));
   if(IsValid(Victim))
   {
    // A wide-agent NavMesh projection can be far from the actual player.
    // Use the live target for melee entry/holding; the projected path only
    // supplies travel, with a small end tolerance instead of the melee radius.
    if(C->TryAttack(Victim))
    {AI->ActiveAction=HeQue->IsJumpSlamming()?TEXT("HeQue: jump slam"):HeQue->IsPsychic()?TEXT("HeQue: psychic lament"):HeQue->IsRifting()?TEXT("HeQue: rift pressure"):HeQue->IsClamping()?TEXT("HeQue: heavy clamp"):TEXT("HeQue: kick");FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;}
    if(FMath::Abs(Victim->GetNavAgentLocation().Z-Feet.Z)<=50.f&&HeQue->GetHorizontalDistanceTo(Victim)<=HeQue->StoppingDistance)
    {AI->StopMovement();C->SetLocomotion(false);}
    else
    {
     const FVector Goal=HeQueArenaNavigation::Goal(*HeQue,Victim->GetNavAgentLocation());
     if(FVector::DistSquared(Feet,Goal)<=FMath::Square(60.f))
     {AI->NotePursuitAttempt();AI->StopMovement();C->SetLocomotion(false);}
     else {C->SetLocomotion(true);AI->NavigateTo(Goal,40.f);}
    }
    if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
    return;
   }
  }
  auto* M10=Cast<AM10Mawcrawler>(AI->GetPawn());
  auto* M10Victim=Cast<APawn>(B->GetValueAsObject(TEXT("Target")));
  if(M10&&!Returning&&B->GetValueAsBool(TEXT("Visible"))&&M10->PrefersRearAttack(M10Victim))
  {
   // Hold a rear target only inside gas range, including during cooldown.
   // Beyond that range, normal navigation turns the M10 and resumes pursuit.
   AI->StopMovement();C->SetLocomotion(false);
  }
  else if(auto* M27=Cast<AMantisM27Monster>(AI->GetPawn()))
  {
   // A moving target can enter melee between knowledge-service updates. Use
   // the live contact query and common attack entry while sight is confirmed;
   // walls, cloak, control and cooldown still pass through CanAttack. A noise
   // investigation must not turn into a melee attack through its Target key.
   APawn* Known=!Returning?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   const bool InMelee=B->GetValueAsBool(TEXT("Visible"))&&IsValid(Known)&&M27->CanMeleeFrom(Known,M27->GetActorLocation(),M27->MeleeStartDistance(Known));
   if(InMelee&&C->TryAttack(Known))
   {
    AI->StopMovement();AI->ActiveAction=TEXT("M27: close melee");
    FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;
   }
   APawn* Victim=InMelee||B->GetValueAsBool(TEXT("Visible"))?Known:nullptr;
   // During cooldown keep closing on a moving target. Stopping as soon as
   // InMelee becomes true let that target leave again before the next swing.
   const float MeleeStop=Victim?FMath::Max(M27->GetSimpleCollisionRadius()+Victim->GetSimpleCollisionRadius()+15.f,
    M27->MeleeStartDistance(Victim)-65.f-FMath::Min(100.f,float(Victim->GetVelocity().Size2D())*.20f)):Stop;
   const bool Reached=Victim
    ? M27->GetCharacterMovement()->IsMovingOnGround()&&InMelee&&M27->GetHorizontalDistanceTo(Victim)<=MeleeStop
    : SameLevel&&FVector::Dist2D(Dest,Feet)<=Stop;
   AI->ActiveAction=M27->bCloaked?TEXT("Cloak: committed ambush approach"):TEXT("M27: melee / pounce approach");
   if(Reached){AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);}
   else C->SetLocomotion(AI->NavigateFeralTo(Dest,MeleeStop,Victim),Returning);
  }
  else if(auto* Mutant=Cast<AMutant3>(AI->GetPawn()))
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   const float FeralStop=Victim?FMath::Max(108.f,Mutant->GetClawStartDistance()-15.f):Stop;
   const bool Reached=Victim
    ? Mutant->GetCharacterMovement()->IsMovingOnGround()&&Mutant->CanClawFrom(Victim,Mutant->GetActorLocation(),FeralStop)
    : SameLevel&&FVector::Dist2D(Dest,Feet)<=Stop;
   if(Reached){AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);}
   else C->SetLocomotion(AI->NavigateFeralTo(Dest,FeralStop,Victim),Returning);
  }
  else if(auto* ForestWolf=Cast<AForestWolfMonster>(AI->GetPawn()))
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   // Zero-latency combat entry (Miner standard): bite, claw, or high-arc pounce the exact tick target enters reach!
   if(!Returning&&IsValid(Victim)&&C->TryAttack(Victim))
   {
    AI->RestoreLedgeOverride();
    FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;
   }
   const FVector LiveDest=(!Returning&&IsValid(Victim))?Victim->GetNavAgentLocation():Dest;
   const bool VertReachable=FMath::Abs(LiveDest.Z-Feet.Z)<=ForestWolf->HuntingHeightTolerance;
   const float WolfStop=Returning?55.f
    :((IsValid(Victim)&&!Cast<AVillageDefenseSection>(Victim))
      ?(VertReachable?FMath::Max(95.f,C->StopRange()):95.f)
      :Stop);
   // Hold hysteresis ONLY while on melee cooldown (70 cm stalking band eliminates Chase<->Idle stutter on tiny backsteps);
   // 0 cm grace when ready so attacks never stall outside reach!
   const float StopGrace=(ForestWolf->State!=EWolfState::Chase && !ForestWolf->IsBiteCooldownReady())?70.f:0.f;
   const bool WithinGoal=VertReachable&&FVector::Dist2D(LiveDest,Feet)<=(WolfStop+StopGrace);
   const bool SightOK=!WithinGoal||Returning||!IsValid(Victim)||ForestWolf->CanBiteFrom(Victim,ForestWolf->GetActorLocation(),WolfStop+StopGrace+30.f);
   const bool AtGoal=WithinGoal&&SightOK;
   if(AtGoal)
   {
    if(!Returning&&!B->GetValueAsBool(TEXT("Visible")))AI->NotePursuitAttempt();
    AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);
    if(!Returning&&IsValid(Victim))
    {
     // Maintain readable first-person melee spacing if player crowds into the wolf's face during cooldown!
     ForestWolf->MaintainCombatSpacing(Victim,Dt);
     ForestWolf->FaceCombatTarget(Victim,Dt,480.f);
    }
   }
   else
   {
    // Full 4-Tier Anti-Stuck Navigation (Detour corridor progress stall detector + Local Corner Bypass + Context Steering + Ally ORCA!)
    const bool bMoved=AI->NavigateTo(LiveDest,WolfStop,0.22f,Dt,Victim);
    C->SetLocomotion(bMoved,Returning);
    if(!bMoved&&!Returning&&IsValid(Victim))ForestWolf->FaceCombatTarget(Victim,Dt,420.f);
   }
  }
  else if(auto* Canine=Cast<AWolfMonster>(AI->GetPawn());Canine&&Canine->bUsePredictiveHunting)
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   const bool Reached=Victim
    ? Canine->GetCharacterMovement()->IsMovingOnGround()&&Canine->CanBiteFrom(Victim,Canine->GetActorLocation(),Stop)
    : SameLevel&&FVector::Dist2D(Dest,Feet)<=Stop;
   if(Reached){AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);}
   else C->SetLocomotion(AI->NavigateFeralTo(Dest,Stop,Victim),Returning);
  }
  else if(auto* Miner=Cast<AMinerZombie>(AI->GetPawn()))
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   // Eliminate BT service/task latency: strike, throw, or howl the exact tick a visible opponent enters reach!
   if(!Returning&&IsValid(Victim)&&C->TryAttack(Victim))
   {
    AI->RestoreLedgeOverride();AI->StopMovement();
    FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;
   }
   const FVector LiveDest=(!Returning&&IsValid(Victim))?Victim->GetNavAgentLocation():Dest;
   const float MaxVertDelta=(!Returning&&(Miner->IsA<ALanternMinerZombie>()||Miner->IsA<ADemolisherMinerZombie>()||Miner->IsA<ABlueCrystalOreSpider>()||Miner->IsA<ABlueCrystalResearcher>()))?420.f:145.f;
   const bool VertReachable=FMath::Abs(LiveDest.Z-Feet.Z)<=MaxVertDelta;
   const bool SightOK=Returning||!IsValid(Victim)||Miner->CanCloseSightToAttack(Victim);
   // Use Miner's own VertReachable (145/420 cm) rather than generic SameLevel (50 cm), so cave ramps/stairs
   // NEVER collapse Stop to 40 cm (smaller than capsule-sum ~65 cm -> infinite capsule-grinding moonwalk)!
   float MinerStop=Stop;
   if(!Returning&&IsValid(Victim)&&!Cast<AVillageDefenseSection>(Victim))
   {
    MinerStop=VertReachable?FMath::Max(92.f,C->StopRange()):92.f;
   }
   // Hold hysteresis while stationary (Idle/Recovery):
   // - Ranged miners (Stop > 300 cm): 65 cm hold ring prevents Idle<->Chase flicker on the throw boundary.
   // - Melee miners during attack cooldown (!AttackCooldownReady): 30 cm hold cushion stops close-range cooldown micro-walking,
   //   dropping immediately to 0 cm once cooldown finishes so ready attacks NEVER stall outside TriggerDist!
   const float StopGrace=(Miner->State!=ENurseState::Chase)
    ?(MinerStop>300.f?65.f:(!Miner->IsMinerAttackCooldownReady()?30.f:0.f))
    :0.f;
   const bool AtGoal=VertReachable&&SightOK&&FVector::Dist2D(LiveDest,Feet)<=(MinerStop+StopGrace);
   if(AtGoal)
   {
    if(!Returning&&!B->GetValueAsBool(TEXT("Visible")))AI->NotePursuitAttempt();
    AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);
    if(!Returning&&IsValid(Victim))Miner->FaceCombatTarget(Victim,Dt,540.f);
   }
   else
   {
    // SetLocomotion ONLY reflects actual active movement — NEVER leave Chase running when genuinely blocked!
    // Serpent uses the shared four-stage pursuit with live target and actual task delta.
    const bool bMoved=Miner->IsA<AChestSerpentElite>()
        ? AI->NavigateTo(LiveDest,MinerStop,.35f,Dt,Victim)
        : AI->NavigateMinerTo(LiveDest,MinerStop,Victim,Dt);
    C->SetLocomotion(bMoved,Returning);
    if(!bMoved&&!Returning&&IsValid(Victim))Miner->FaceCombatTarget(Victim,Dt,480.f);
   }
  }
  else if(auto* Bat=Cast<AAbyssalChoirMatriarch>(AI->GetPawn()))
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   const FVector Goal=IsValid(Victim)?Victim->GetNavAgentLocation():Dest;
   if(IsValid(Victim)&&C->TryAttack(Victim))
   {
    AI->RestoreLedgeOverride();C->SetLocomotion(false);
    FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;
   }
   // Use the same live target, vertical tolerance and ready strike as the attack gate.
   // A generic 50 cm step test used to collapse the stop to 40 cm on ramps.
   const bool AtGoal=IsValid(Victim)?Bat->ShouldHoldForMelee(Victim,Stop):
    (FMath::Abs(Goal.Z-Feet.Z)<=(Returning?50.f:135.f)&&FVector::Dist2D(Goal,Feet)<=Stop);
   if(AtGoal)
   {
    if(!Returning&&!IsValid(Victim))AI->NotePursuitAttempt();
    AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);
    if(IsValid(Victim))Bat->FaceTarget(Victim,Dt);
   }
   else
   {
    const bool bMoved=AI->NavigateTo(Goal,Stop,.35f,Dt,Victim);
    C->SetLocomotion(bMoved,Returning);
    if(!bMoved&&Victim)Bat->FaceTarget(Victim,Dt);
   }
  }
  else if(auto* Knight=Cast<ABlueCrystalKnight>(AI->GetPawn()))
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   if(!Returning&&IsValid(Victim)&&C->TryAttack(Victim))
   {
    AI->RestoreLedgeOverride();AI->StopMovement();
    FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;
   }
   const FVector LiveDest=(!Returning&&IsValid(Victim))?Victim->GetNavAgentLocation():Dest;
   const bool VertOK=FMath::Abs(LiveDest.Z-Feet.Z)<=160.f;
   if(VertOK&&FVector::Dist2D(LiveDest,Feet)<=Stop)
   {
    if(!Returning&&!B->GetValueAsBool(TEXT("Visible")))AI->NotePursuitAttempt();
    AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);
   }
   else
   {
    const bool bMoved=AI->NavigateTo(LiveDest,Stop,0.35f,Dt,Victim);
    C->SetLocomotion(bMoved,Returning);
   }
  }
  else if(auto* Contract=Cast<IMonsterAIContract>(AI->GetPawn()))
  {
   APawn* Victim=!Returning&&B->GetValueAsBool(TEXT("Visible"))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   if(!Returning&&IsValid(Victim)&&C->TryAttack(Victim))
   {
    AI->RestoreLedgeOverride();
    if(!Contract->KeepPathOnMonsterAttackHandoff())AI->StopMovement();
    C->SetLocomotion(false);
    FinishLatentTask(Owner,EBTNodeResult::Succeeded);return;
   }
   const FVector LiveDest=(!Returning&&IsValid(Victim))?Victim->GetNavAgentLocation():Dest;
   const float VertTol=FMath::Max(60.f,Contract->GetMonsterVerticalTolerance());
   const bool VertOK=FMath::Abs(LiveDest.Z-Feet.Z)<=VertTol;
   const float DefaultStop=Returning?55.f:((IsValid(Victim)&&VertOK)?C->StopRange():40.f);
   const float HoldGrace=(!Returning&&IsValid(Victim))?FMath::Max(0.f,Contract->GetMonsterStopHoldGrace()):0.f;
   const bool Anchored=Contract->IsMonsterAnchored();
   const bool WithinGoal=Anchored||(VertOK&&FVector::Dist2D(LiveDest,Feet)<=(DefaultStop+HoldGrace));
   const bool SightOK=Anchored||!WithinGoal||Returning||!IsValid(Victim)||Contract->HasMonsterCloseSight(Victim);
   if(WithinGoal&&SightOK)
   {
    if(!Anchored&&!Returning&&!B->GetValueAsBool(TEXT("Visible")))AI->NotePursuitAttempt();
    AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);
    if(!Returning&&IsValid(Victim))Contract->FaceMonsterCombatTarget(Victim,Dt);
   }
   else
   {
    // A close-sight veto means the visible blackboard entry is insufficient
    // for melee. Reuse the obstructed pursuit path, or AlreadyAtGoal can
    // immediately accept the exact combat stop the contract just rejected.
    const bool bMoved=AI->NavigateTo(LiveDest,SightOK?DefaultStop:40.f,0.22f,Dt,SightOK?Victim:nullptr);
    C->SetLocomotion(bMoved,Returning);
    if(!bMoved&&!Returning&&IsValid(Victim))Contract->FaceMonsterCombatTarget(Victim,Dt);
    // Straight halberd pursuit feeds movement input every frame. Restarting the
    // task every 250 ms drops a frame of input and brakes the guard at low Hz.
    // Attack, hold, lost-target and return decorators still interrupt the task.
    if(bMoved && IsValid(Victim) && AI->GetPawn()->IsA<APriestessGuardLord>())return;
   }
  }
  else if(SameLevel&&FVector::Dist2D(Dest,Feet)<=Stop)
  {
   if(!Returning&&!B->GetValueAsBool(TEXT("Visible")))AI->NotePursuitAttempt();
   AI->RestoreLedgeOverride();AI->StopMovement();C->SetLocomotion(false);
   if(!Returning&&B->GetValueAsBool(TEXT("Visible")))
   {
    if(auto* M25=Cast<AVortexCofferM25>(AI->GetPawn()))M25->FaceNearbyTarget(M10Victim,Dt);
    if(auto* Warden=Cast<ANightWardenMonster>(AI->GetPawn()))Warden->FaceMeleeTarget(Cast<APawn>(B->GetValueAsObject(TEXT("Target"))),Dt);
   }
  }
  else
  {
   APawn* VisibleVictim=(!Returning&&B->GetValueAsBool(TEXT("Visible")))?Cast<APawn>(B->GetValueAsObject(TEXT("Target"))):nullptr;
   const bool bMoved=AI->NavigateTo(Dest,Stop,0.65f,Dt,VisibleVictim);
   C->SetLocomotion(bMoved,Returning);
  }
 }
 if(Elapsed>=.25f)FinishLatentTask(Owner,EBTNodeResult::Succeeded);
}
EBTNodeResult::Type UBTTask_MonsterAction::AbortTask(UBehaviorTreeComponent& Owner,uint8* Memory)
{
 if(auto* AI=Owner.GetAIOwner())
 {
  FScopedMonsterBTExecution BTGuard(Cast<AMonsterAIController>(AI));
  if(auto* MonsterAI=Cast<AMonsterAIController>(AI)){MonsterAI->StopWander();MonsterAI->RestoreLedgeOverride();}
  const auto* B=Owner.GetBlackboardComponent();
  const bool MantisAttackHandoff=Action==EMonsterAction::Pursue&&(Cast<AMantisM27Monster>(AI->GetPawn())||Cast<AAbyssalChoirMatriarch>(AI->GetPawn()))&&B&&
   B->GetValueAsBool(TEXT("CanAttack"))&&!B->GetValueAsBool(TEXT("Hold"))&&!B->GetValueAsBool(TEXT("Returning"));
  // Keep the path only across this pursuit -> attack handoff. Successful
  // melee/pounce stops it itself; control, return and other aborts still stop.
  const auto* Unknown=Cast<AUnknownHumanoid>(AI->GetPawn());
  const bool MeleeAttackHandoff=Action==EMonsterAction::Pursue && Unknown && !Unknown->IsRanged() && B &&
   B->GetValueAsBool(TEXT("CanAttack")) && B->GetValueAsBool(TEXT("Visible")) &&
   !B->GetValueAsBool(TEXT("Hold")) && !B->GetValueAsBool(TEXT("Returning"));
  const bool MinerAttackHandoff=Action==EMonsterAction::Pursue && Cast<AMinerZombie>(AI->GetPawn()) && B &&
   B->GetValueAsBool(TEXT("CanAttack")) && B->GetValueAsBool(TEXT("Visible")) &&
   !B->GetValueAsBool(TEXT("Hold")) && !B->GetValueAsBool(TEXT("Returning"));
  const bool KnightAttackHandoff=Action==EMonsterAction::Pursue && Cast<ABlueCrystalKnight>(AI->GetPawn()) && B &&
   B->GetValueAsBool(TEXT("CanAttack")) && B->GetValueAsBool(TEXT("Visible")) &&
   !B->GetValueAsBool(TEXT("Hold")) && !B->GetValueAsBool(TEXT("Returning"));
  const auto* Contract=Cast<IMonsterAIContract>(AI->GetPawn());
  const bool ContractAttackHandoff=Action==EMonsterAction::Pursue && Contract && Contract->KeepPathOnMonsterAttackHandoff() && B &&
   B->GetValueAsBool(TEXT("CanAttack")) && B->GetValueAsBool(TEXT("Visible")) &&
   !B->GetValueAsBool(TEXT("Hold")) && !B->GetValueAsBool(TEXT("Returning"));
  const bool ForestWolfAttackHandoff=Action==EMonsterAction::Pursue && AI->GetPawn() && AI->GetPawn()->ActorHasTag(TEXT("ForestWolf")) && B &&
   B->GetValueAsBool(TEXT("CanAttack")) && B->GetValueAsBool(TEXT("Visible")) &&
   !B->GetValueAsBool(TEXT("Hold")) && !B->GetValueAsBool(TEXT("Returning"));
  if(!MantisAttackHandoff && !MeleeAttackHandoff && !MinerAttackHandoff && !KnightAttackHandoff && !ContractAttackHandoff && !ForestWolfAttackHandoff)AI->StopMovement();
  if(auto* M09=Cast<AHangingBellM09>(AI->GetPawn()))M09->StopCeiling();
  if(auto* M08=Cast<ALurkerM08Monster>(AI->GetPawn()))M08->StopSurfaceNavigation();
 }
 return EBTNodeResult::Aborted;
}
UBTService_MonsterKnowledge::UBTService_MonsterKnowledge(){NodeName=TEXT("Update perception and combat facts");Interval=.1f;RandomDeviation=0;bCallTickOnSearchStart=true;}
void UBTService_MonsterKnowledge::ScheduleNextTick(UBehaviorTreeComponent& Owner,uint8* Memory)
{
 // Keep search-start/urgent updates immediate and the existing frequency.
 // Fixed per-owner phase spreads regular services without storing mutable
 // state on a BT template shared by all monsters or delaying combat ticks.
 const auto* AI=Owner.GetAIOwner();
 if(!AI||!Owner.GetWorld()||RandomDeviation>0.f){Super::ScheduleNextTick(Owner,Memory);return;}
 const double Period=FMath::Max(.001f,Interval);
 const uint32 PhaseKey=AI->GetUniqueID()*2654435761u;
 const double Phase=double(PhaseKey&65535u)/65536.*Period;
 const double Now=Owner.GetWorld()->GetTimeSeconds();
 const double Remainder=FMath::Fmod(Now+Phase,Period);
 SetNextTickTime(Memory,float(FMath::Max(.00001,Period-Remainder)));
}
void UBTService_MonsterKnowledge::TickNode(UBehaviorTreeComponent& Owner,uint8* Memory,float Dt)
{
 TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_KnowledgeService);
 Super::TickNode(Owner,Memory,Dt);
 if(auto* AI=Cast<AMonsterAIController>(Owner.GetAIOwner()))
 {
  FScopedMonsterBTExecution BTGuard(AI);
  AI->UpdateKnowledge();
 }
}
void UBTDecorator_MonsterFlag::Configure(FName Key){BlackboardKey.SelectedKeyName=Key;OperationType=uint8(EBasicKeyOperation::Set);FlowAbortMode=EBTFlowAbortMode::Both;NotifyObserver=EBTBlackboardRestart::ResultChange;NodeName=Key.ToString();}
