#include "BelltailSerpentLord.h"
#include "../Movement/EntityBodyContact.h"
#include "MonsterAIController.h"
#include "../Dungeons/HedgeThornBell.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace Belltail
{
	// F53 hammer's leading bronze ridge, not the end bone above the contact patch.
	// UE pose after mesh yaw correction. Shell +/-Y section at Z=-123.4 is 80 cm.
	const FVector HammerFace(-107.8, 5.7, 409.5);
	constexpr double ShellRadius = 80.;
}

void ABelltailSerpentLord::BindBell(AHedgeThornBell* ArenaBell, const FBox& Bounds)
{
	if (!HasAuthority() || !IsValid(ArenaBell) || !Bounds.IsInsideOrOn(ArenaBell->GetActorLocation())) return;
	Bell = ArenaBell;
	Arena = Bounds;
	Tags.AddUnique(TEXT("HedgeMaze.ThornBellLord"));
	NextBell = Clock() + 7.;
}

bool ABelltailSerpentLord::IsBellAction() const
{
	return Motion.Move == EMove::IdleToResonanceCharge || Motion.Move == EMove::ResonanceCharge ||
		Motion.Move == EMove::ResonanceChargeToIdle || Motion.Move == EMove::BellStrike_Whip;
}

bool ABelltailSerpentLord::BeginApproach()
{
	auto* AI = Cast<AMonsterAIController>(GetController());
	if (!AI || !AI->bDecisionEnabled || !AHedgeThornBell::IsArenaPlayer(AI->GetEncounterTarget(), Arena)) return false;
	const FVector ToBell = Bell->GetActorLocation() - GetActorLocation();
	const FVector Axis = Bell->SwingDirection();
	ApproachDirection = (Axis | ToBell) >= 0. ? Axis : -Axis;
	bAtEntrance = ToBell.Size2D() < 170.;
	bChangedSide = false;
	bApproaching = true;
	SwitchSideAt = Clock() + 5.5;
	ApproachDeadline = Clock() + 11.;
	AI->StopMovement();
	AI->UpdateKnowledge();
	return true;
}

void ABelltailSerpentLord::AbortBell()
{
	bApproaching = false;
	NextBell = FMath::Max(NextBell, Clock() + 4.);
	StopTravel();
	Enter(EMove::Idle);
}

void ABelltailSerpentLord::UpdateApproach(float Dt)
{
	auto* AI = Cast<AMonsterAIController>(GetController());
	if (!AI || !AI->bDecisionEnabled || !Bell.IsValid() || Clock() >= ApproachDeadline ||
		!AHedgeThornBell::IsArenaPlayer(AI->GetEncounterTarget(), Arena))
	{
		AbortBell();
		return;
	}
	const FVector Origin = Bell->GetActorLocation();
	const FVector Feet = GetNavAgentLocation();
	if (!bChangedSide && Clock() >= SwitchSideAt)
	{
		AI->StopMovement();
		bChangedSide = true;
		bAtEntrance = false;
		ApproachDirection *= -1.;
	}
	const FVector Entrance = Origin - ApproachDirection * 270.;
	if (FVector::Dist2D(Feet, Entrance) <= 72.) bAtEntrance = true;
	const FRotator Yaw = ApproachDirection.Rotation();
	const FVector Goal = Origin - ApproachDirection * Belltail::ShellRadius -
		Yaw.RotateVector(FVector(Belltail::HammerFace.X, Belltail::HammerFace.Y, 0));
	const double Error = FVector::Dist2D(Feet, Goal);
	if (!bAtEntrance || Error > 48.)
	{
		// Same path cache, failed-corner bypass and context steering as regular pursuit.
		const bool bMoving = AI->NavigateTo(bAtEntrance ? Goal : Entrance, bAtEntrance ? 22.f : 54.f, .22f, Dt);
		SetTravel(bMoving, true);
		return;
	}
	// The nav goal may be projected onto a nearby polygon. Close only the final few centimetres
	// with a swept move; a blocked position never starts the clip or deals a remote hit.
	AI->StopMovement();
	GetCharacterMovement()->StopMovementImmediately();
	if (!GetCharacterMovement()->IsMovingOnGround() || FMath::Abs(Feet.Z-Origin.Z) > 16.) return;
	const FVector Step = (Goal-Feet).GetSafeNormal2D() * FMath::Min(Error, 165. * Dt);
	const auto* Bodies=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
	AddActorWorldOffset(Bodies?Bodies->LimitAttackStep(this,Step):Step, true);
	SetActorRotation(FRotator(0, FMath::FixedTurn(GetActorRotation().Yaw, Yaw.Yaw, 270.*Dt), 0));
	if (FVector::Dist2D(GetActorLocation(), Goal) > 1.5 || !GetActorRotation().Equals(Yaw, .5)) return;
	bApproaching = false;
	bWalking = false;
	Enter(EMove::IdleToResonanceCharge);
}

void ABelltailSerpentLord::StrikeBell()
{
	const FVector Feet = GetActorLocation() - FVector::UpVector * GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Face = Feet + GetActorQuat().RotateVector(Belltail::HammerFace);
	const bool bRang = Bell.IsValid() && GetCharacterMovement()->IsMovingOnGround() &&
		Bell->StrikeWithTail(this, Face, GetActorForwardVector(), BellSlowSeconds);
	NextBell = Clock() + (bRang ? BellCooldown : 4.f);
}
