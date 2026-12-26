#include "BelltailDrum.h"
#include "BelltailSerpentLord.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Dungeons/HedgeThornBell.h"
#include "../FPSGAMECharacter.h"
#include "../Skills/MagicOcclusion.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

void ABelltailSerpentLord::EndDrum()
{
	if (bDrumAddedAnchor) Tags.Remove(TEXT("KnockbackImmune"));
	bDrumAddedAnchor = false;
	CounterPlayer.Reset();
}

bool ABelltailSerpentLord::CounterDrum(AHedgeThornBell* Source, APawn* Striker)
{
	using namespace BelltailDrum;
	if (!HasAuthority() || Motion.Move != EMove::TailDrum || IsMonsterDead() || IsActorBeingDestroyed() ||
		!IsValid(Source) || Source != Bell.Get() || !AHedgeThornBell::IsArenaPlayer(Striker, Arena)) return false;

	// Use the authoritative contact time, independently of actor tick order.
	// Half-open 30-frame interval: hits exactly at release belong to the wave.
	const double Frame = (Clock() - Motion.Start) * 60.;
	const int32 Index = WindowIndex(Frame);
	if (Index < 0 || Index >= Count || Frame >= Contact(Index) + HalfWindow) return false;
	const uint16 Bit = uint16(1u << Index);
	if (Drum.CounterMask & Bit) return false;
	Drum.CounterMask |= Bit;
	CounterPlayer = Striker;
	ForceNetUpdate();
	// An early third strike is armed until the hammer actually lands.
	if (Frame >= Contact(Index) && Streak(Drum.CounterMask, Index) == 3) BreakDrum();
	return true;
}

void ABelltailSerpentLord::BreakDrum()
{
	Drum.BrokenAt = Clock();
	APawn* Striker = CounterPlayer.Get();
	Enter(EMove::Idle);
	// Release the anchor and reduction before dispatching the synchronous stun.
	Combat->ReceiveStun(Striker, BelltailDrum::BreakSeconds, 0.f);
	if (!IsMonsterDead() && Motion.Move != EMove::Stun_WeakpointOpen)
	{
		ControlEnd = FMath::Max(ControlEnd, Drum.BrokenAt + BelltailDrum::BreakSeconds);
		StopTravel();
		Enter(EMove::Stun_WeakpointOpen);
	}
}

void ABelltailSerpentLord::AdvanceDrum(double Age)
{
	using namespace BelltailDrum;
	const uint16 Serial = Motion.Serial;
	// Sweep the full crossed band, at most once per authored sample.
	const int32 Frame = FMath::FloorToInt(FMath::Min(Age, Duration) * 60.);
	if (Frame <= LastFrame) return;
	if (Drum.bHasBell && !Bell.IsValid()) { CancelMonsterAttack(); return; }
	// A forced teleport cannot leave a damaging ring at the abandoned patch.
	const FVector Patch = GetNavAgentLocation() + GetActorQuat().RotateVector(LocalPatch);
	if (FVector::DistSquared2D(Patch, Drum.Origin) > FMath::Square(24.) ||
		FMath::Abs(Patch.Z - Drum.Origin.Z) > 50.) { CancelMonsterAttack(); return; }

	while (DrumBeat < Count)
	{
		const int32 HitFrame = Contact(DrumBeat);
		const double Phase = Frame - HitFrame;
		if (Phase < 0.) break;
		const int32 Chain = Streak(Drum.CounterMask, DrumBeat);
		if (Chain == 3) { BreakDrum(); return; }
		if (!Chain)
		{
			// Give even a player standing on the hammer the entire counter
			// window. The expanding crest leaves the patch only after it closes.
			if (Phase < HalfWindow) break;
			const float Prior = LastFrame - HitFrame;
			const float From = Prior < HalfWindow ? 0.f : WaveRadius(Prior);
			const float To = WaveRadius(Phase);
			if (To > From) SweepDrum(From, To);
			if (Motion.Serial != Serial || IsMonsterDead() || IsActorBeingDestroyed()) return;
			if (Phase < HalfWindow + Travel) break;
		}
		HitSet.Reset();
		++DrumBeat;
	}
	LastFrame = float(Frame);
	if (Age >= Duration)
	{
		NextAttack = Clock() + .24;
		Enter(EMove::Idle);
	}
}

void ABelltailSerpentLord::SweepDrum(float Previous, float Radius)
{
	const uint16 Serial = Motion.Serial;
	const FVector Center = Drum.Origin;
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), Center, Radius + 90.f, Opponents);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(BelltailDrumSight), true, this);
	for (APawn* Pawn : Opponents)
	{
		if (!IsValid(Pawn)) continue;
		Query.AddIgnoredActor(Pawn);
		Query.AddIgnoredActor(MonsterTargeting::ContactBody(Pawn));
		Pawn->ForEachAttachedActors([&Query](AActor* A) { Query.AddIgnoredActor(A); return true; });
	}
	for (APawn* Victim : Opponents)
	{
		if (Motion.Serial != Serial || IsMonsterDead() || IsActorBeingDestroyed()) return;
		if (!MonsterTargeting::IsLivingOpponent(Victim) || HitSet.Contains(Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		if (!IsValid(Body)) continue;
		const FVector Point = Body->GetActorLocation();
		if (Arena.IsValid && !Arena.IsInsideOrOn(Point)) continue;
		float R = 0.f, HH = 0.f;
		Body->GetSimpleCollisionCylinder(R, HH);
		const double Dist = FVector::Dist2D(Center, Point);
		if (Dist - R > Radius || Dist + R < Previous) continue;
		// Commit the crossing before dispatch. A successful dodge, clean jump
		// or cover consumes this beat, including the visual wake behind it.
		HitSet.Add(Victim);
		if (!Victim->CanBeDamaged() || FMath::Abs(Point.Z - HH - Center.Z) > 48.) continue;
		const auto* HP = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const auto* Player = Cast<AFPSGAMECharacter>(Victim);
		if ((HP && HP->IsInvulnerable()) || (Player && Player->IsDodging())) continue;
		if (!MagicOcclusion::HasExposure(GetWorld(), Body, Center + FVector(0,0,38), Query, this)) continue;
		const float Raw = MonsterDamageBalance::Limit(MagicAttack, 95.f);
		const float Applied = UGameplayStatics::ApplyDamage(Victim, Raw, GetController(), this, UStatusMagicDamage::StaticClass());
		if (Motion.Serial != Serial || IsMonsterDead() || IsActorBeingDestroyed()) return;
		if (Applied > 0.f && MonsterTargeting::IsLivingOpponent(Victim))
			if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim)) Status->AddStun(1.f);
	}
}
