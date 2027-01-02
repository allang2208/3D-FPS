#pragma once
#include "CoreMinimal.h"
#include "AIController.h"
#include "MonsterContextSteering.h"
#include "Perception/AIPerceptionTypes.h"
#include "MonsterAIController.generated.h"
class UBehaviorTree;
class UAIPerceptionComponent;
class UMonsterCombatComponent;
struct FMonsterPursuitLimits;
class AChapelShrine;
UCLASS()
class FPSGAME_API AMonsterAIController : public AAIController
{
 GENERATED_BODY()
public:
 AMonsterAIController();
 virtual ETeamAttitude::Type GetTeamAttitudeTowards(const AActor& Other) const override;
 virtual void OnPossess(APawn* Pawn) override;
 virtual void OnUnPossess() override;
 virtual void OnMoveCompleted(FAIRequestID RequestID,const FPathFollowingResult& Result) override;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="MonsterAI") TObjectPtr<UBehaviorTree> Behavior;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="MonsterAI") float MemorySeconds=12.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="MonsterAI|Alert",meta=(ClampMin="0",Units="cm")) float GroupAlertRadius=1200.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="MonsterAI|Alert",meta=(ClampMin="1",Units="s")) float GroupAlertCooldown=5.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="MonsterAI|Alert",meta=(ClampMin="0",Units="s")) float PassiveDiscoveryDelayMin=1.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="MonsterAI|Alert",meta=(ClampMin="0",Units="s")) float PassiveDiscoveryDelayMax=2.f;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="MonsterAI") FString ActiveAction;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="MonsterAI") int32 NavigationRequests=0;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="MonsterAI") bool bNavigationFailed=false;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="MonsterAI") bool bDecisionEnabled=true;
 void UpdateKnowledge();
 void RequestStopLogicSafe(const TCHAR* Reason);
 void EnterBTNodeExecution() { ++BTExecutionDepth; }
 void ExitBTNodeExecution() { BTExecutionDepth = FMath::Max(0, BTExecutionDepth - 1); }
 void RememberDamage(APawn* Attacker);
 bool CanSeePlayer(APawn* Player,bool RequireFacing,bool DamageEvidence=false) const;
 /** Soft-alerts an idle monster to engage Target without hard-locking out normal threat switches to players. */
 void AlertToTarget(APawn* Target);
 bool IsAnchoredPhase() const;
 bool IsReturningHome() const { return bReturning; }
 /** The encounter owns this lock and destroys/releases it on exit, death or completion. */
 void SetEncounterTarget(APawn* Player);
 /** Combat opener, not a forced duel. Only participating players may take focus. */
 void SetSharedEncounterTarget(APawn* Player,const FBox& Bounds=FBox(ForceInit));
 /** Only raiders opt into a permanent objective; normal perception still discovers players. */
 void SetNightRaidObjective(AChapelShrine* Shrine);
 APawn* GetEncounterTarget() const { return EncounterTarget.Get(); }
 void NotePursuitAttempt();
 /** Shared area membership permits local warnings; it does not reveal a player. */
 void SetEncounterArea(AActor* Area) { EncounterArea=Area; }
 bool NavigateTo(FVector Destination,float Acceptance,float RepathInterval=.65f,float DeltaSeconds=.016f,APawn* VisibleTarget=nullptr);
 bool IsActivelySteering() const;
 void RestoreLedgeOverride();
 bool ShouldAvoidNavigationGoal(const FVector& Goal,float Radius=75.f) const;
 /** Idle is a persistent BT task; never rebuild a wander path on each tick. */
 void TickWander();
 void StopWander();
 float IdleMovementScale() const { return bWanderActive ? .5f : 1.f; }
 bool IsWandering() const { return bWanderActive; }
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="MonsterAI|Wander",meta=(ClampMin="100",Units="cm")) float WanderRadius=800.f;
 /** Mutant / opt-in canine pursuit, with attack positions and bounded blocked-path retries. */
 bool NavigateFeralTo(FVector Destination,float Acceptance,APawn* VisibleTarget);
 /** Mine zombie family (Miner/Lantern/Foreman) zero-stall 3-tier pursuit: complete NavMesh -> partial/ring -> direct obstacle-slide steering. */
 bool NavigateMinerTo(FVector Destination,float Acceptance,APawn* VisibleTarget,float DeltaSeconds);
 UMonsterCombatComponent* Combat() const;
 UFUNCTION(BlueprintCallable,Category="MonsterAI") void SetDecisionEnabled(bool Enabled);
 UFUNCTION(BlueprintCallable,Category="MonsterAI|Editor") static bool BuildTree(UBehaviorTree* Tree);
 UFUNCTION(BlueprintCallable,Category="MonsterAI|Editor",meta=(WorldContext="Context")) static bool BuildNavigationBounds(UObject* Context,FVector Center,FVector Extent);
private:
 UPROPERTY() TObjectPtr<UAIPerceptionComponent> Senses;
 UFUNCTION() void Perceived(AActor* Actor,FAIStimulus Stimulus);
 void RefreshKnowledge(APawn* SeenInThisUpdate);
 void ResetPursuitMovement();
 FMonsterPursuitLimits PursuitLimits(const UMonsterCombatComponent& Component) const;
 bool CanResumeTarget(const APawn* Candidate, const UMonsterCombatComponent& Component) const;
 void AssignEncounterTarget(APawn* Player,bool Shared,const FBox& Bounds);
 bool AdmitSightPoll(double Now,bool Raid);
 bool TryThreatSwitch(UMonsterCombatComponent& Component,bool Visible,double Now);
 void SwitchCombatFocus(APawn* Player);
 double NextSightPoll = 0.;
 FBox EncounterBounds = FBox(ForceInit);
 bool bSharedEncounter = false;
 bool bHostedDungeonEncounter = false;
 bool CanHuntArtisans() const;
 bool IsCombatOpponent(const APawn* Candidate) const;
 TWeakObjectPtr<APawn> KnownTarget;
 TWeakObjectPtr<AChapelShrine> NightRaidObjective;
 TWeakObjectPtr<class AVillageDefenseSection> RaidBarrier;
 FVector RaidBarrierApproach=FVector::ZeroVector;
 double NextBarrierSearch=0.;
 void PublishNightRaidObjective();
 double NextRaidSearch=0.;
 uint8 RaidSearchStep=0;
 FVector RaidSearchPoint=FVector::ZeroVector;
 TWeakObjectPtr<APawn> EncounterTarget;
 TWeakObjectPtr<AActor> EncounterArea;
 void CheckForStalledPursuit(double Now);
 APawn* FindReplacement(bool Stalled,bool AttackOnly=false);
 void RememberAlternate(APawn* Player);
 TMap<TWeakObjectPtr<APawn>,double> AlternateEvidence, FailedPlayers;
 TWeakObjectPtr<APawn> ProgressTarget;
 FVector ProgressPosition=FVector::ZeroVector;
 double LastAttempt=-100.,LastTravel=0.,LastClosure=0.,BestDistance=0.,NextAlternativeCheck=0.;
 bool bAwaitingReplacement=false;
 bool bEncounterOwnsTarget=false;
 uint32 AlternativeRouteCursor=0;
 void DiscoverPlayer(APawn* Player,bool Broadcast,bool ReturnHit=false);
 void BroadcastGroupAlert();
 void ConsumePassiveDiscovery();
 TWeakObjectPtr<APawn> PendingDamageTarget;
 float NextBroadcast=0.f,EvidenceLifetime=12.f,PassiveDiscoveryAt=-1.f;
 bool bConfirmedTarget=false,bPendingGroupAlert=false;
 FVector LastKnown=FVector::ZeroVector,LastDestination=FVector::ZeroVector;
 float LastEvidence=-100.f,LastMove=-100.f;
 bool bReturning=false;
 // A hit can extend a pursuit once. After the hard limit, another outward
 // response requires a retreat inside the normal radius and a fresh hit.
 enum class ELeashPhase : uint8 { Open, Withdrawing, Countering, Exhausted };
 ELeashPhase LeashPhase=ELeashPhase::Open;
 void PauseWander(float Now,bool Failed);
 bool ChooseWanderDestination();
 FRandomStream WanderRandom;
 FVector WanderGoal=FVector::ZeroVector,WanderProgressPosition=FVector::ZeroVector;
 float NextWanderUpdate=0.f,NextWanderMove=0.f,WanderProgressTime=0.f,WanderDeadline=0.f;
 uint8 WanderFailures=0;
 bool bWanderActive=false,bWanderMoving=false;
 // Only common pursuit requests own this receipt; wander/feral/cloak paths keep their own recovery.
 FAIRequestID PursuitRequest=FAIRequestID::InvalidRequest;
 FVector PursuitDestination=FVector::ZeroVector,FailedPursuitDestination=FVector::ZeroVector;
 double FailedPursuitUntil=0.;
 float LastPursuitAcceptance=-1.f;
 uint8 ApproachSearchOffset=0;
 bool bHillsPursuitRecovery=false;
 bool bHillsPawnInvoker=false;
 FVector PursuitProgressPosition=FVector::ZeroVector;
 double PursuitProgressTime=0.;
 float PursuitRemainingLength=MAX_flt;
 double PursuitDirectSteerUntil=0.;
 FVector LocalBypassPoint=FVector::ZeroVector;
 double LocalBypassUntil=0.;
 FMonsterSteerMemory SteerMemory;
 bool bSavedLedgeOverride=false;
 bool bOriginalCanWalkOffLedges=false;
 double LastConfirmedSightTime=-100.;
 double MinerLastSightTime=-100.;
 double MinerDirectSteerUntil=0.;
 FVector MinerLastProgressPos=FVector::ZeroVector;
 double MinerLastProgressTime=0.;
 double LastNavigateMinerAt=-100.;
 int32 BTExecutionDepth=0;
 bool bPendingDeadStopLogic=false;
 void ApplyTempLedgeOverride(class UCharacterMovementComponent* Move,bool bAllowSafeStep);
 void RememberNavigationFailure(const FVector& Destination);
};
