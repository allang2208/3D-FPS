#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "MonsterAIContract.generated.h"

class APawn;

UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UMonsterAIContract : public UInterface
{
	GENERATED_BODY()
};

/**
 * Default AI / Combat contract for all newly added monsters (2026-12-13).
 *
 * Implementing this interface alongside:
 *   1. UMonsterCharacterMovementComponent (via SetDefaultSubobjectClass in ctor)
 *   2. UMonsterCombatComponent
 *   3. AIControllerClass = AMonsterAIController::StaticClass() (auto-loads BT_Monster) + AutoPossessAI = PlacedInWorldOrSpawned
 *
 * automatically enrolls the monster in the full 4-tier anti-stuck NavMesh + LocalBypass + ContextSteering
 * pursuit pipeline, friend-transparent sight, Freeze/Petrify/Parry/Toughness interrupts, FinishReaction,
 * and live-target BT attack dispatch with ZERO hardcoded edits in MonsterCombatComponent / MonsterBTNodes /
 * MonsterAIController / CombatStatusFormula.
 */
class FPSGAME_API IMonsterAIContract
{
	GENERATED_BODY()

public:
	virtual bool IsMonsterDead() const = 0;
	virtual bool IsMonsterControlled() const { return false; }
	virtual bool IsMonsterBusy() const { return false; }
	// Permanent/phase-specific anchors can still turn and attack, but cannot walk home.
	virtual bool IsMonsterAnchored() const { return false; }
	virtual bool IsMonsterKnockedDown() const { return false; }
	virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds) { return false; }
	virtual void ExtendMonsterKnockdownControl(float Seconds) {}
	virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const { return false; }

	virtual void SetMonsterTarget(APawn* Target) {}
	virtual bool CanMonsterAttack(APawn* Target) const { return false; }
	virtual bool TryStartMonsterAttack(APawn* Target) { return false; }
	virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) {}

	virtual float GetMonsterAggroRange() const { return 1800.f; }
	virtual float GetMonsterLeashRange() const { return 3200.f; }
	virtual float GetMonsterStopRange() const { return 150.f; }
	virtual FVector GetMonsterHome() const { return FVector::ZeroVector; }
	virtual void OnMonsterReachedHome() {}

	virtual void InterruptMonsterAttack(float Seconds) {}
	virtual void FinishMonsterHitReaction() {}
	virtual void CancelMonsterAttack() {}
	virtual void FaceMonsterCombatTarget(APawn* Target, float DeltaSeconds) {}

	virtual float GetMonsterVerticalTolerance() const { return 165.f; }
	virtual bool HasMonsterCloseSight(APawn* Target) const { return true; }
	virtual float GetMonsterStopHoldGrace() const { return 0.f; }
	virtual bool UsesMonsterOmniSight() const { return false; }
	virtual bool UsesMonsterFriendTransparentSight() const { return true; }
	virtual bool KeepPathOnMonsterAttackHandoff() const { return true; }
	/** A scripted world objective is using NavigateTo while normal combat decisions are held. */
	virtual bool OwnsMonsterObjectivePath() const { return false; }
	virtual bool OwnsMonsterReactionPresentation() const { return true; }
};
