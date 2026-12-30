#include "BelltailSerpentLord.h"
#include "MonsterMeleeFootwork.h"
#include "BelltailShriek.h"
#include "BelltailDrum.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterDamageBalance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Dungeons/HedgeThornBell.h"
#include "../Skills/EnemyAttackDamage.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "BoundCongregateCaptureComponent.h"
#include "SymbioticHeartGrabComponent.h"
#include "FleshHandMonster.h"

namespace Belltail
{
	using EAttack = EBelltailMove;
	struct FAimWindow
	{
		int32 Begin, Lock, Contact;
		float Strength, MaxLead, DegreesPerSecond;
		float YawBias = 0.f;
	};

	struct FApproach
	{
		FAimWindow Aim;
		int32 DriveEnd;
		float BaseRange, MaxAdvance, StandOff, ExtraTravel;
	};

	// Only BaseRange takes the global multiplier. Advance must be travelled
	// in the world before the shorter, animation-local hit test is allowed.
	FApproach Approach(EAttack Move)
	{
		switch (Move)
		{
		case EAttack::FangBite:        return {{0,23,32,.92f,100.f,500.f},23,238.f,0.f,0.f,0.f};
		case EAttack::CoilLunge:       return {{0,21,46,.96f,210.f,440.f},42,282.f,260.f,382.f,210.f};
		case EAttack::TailHammerSweep: return {{0,26,43,.88f,112.f,420.f},37,240.f,40.f,292.f,90.f};
		case EAttack::TailGroundSlam:  return {{0,64,80,.88f,150.f,245.f},64,230.f,0.f,0.f,0.f};
		case EAttack::SonicShriek:     return {{0,26,34,.90f,100.f,360.f},26,430.f,0.f,0.f,0.f};
		default:                       return {};
		}
	}

	const APawn* BodyOf(APawn* Victim)
	{
		const auto* Body = MonsterTargeting::ContactBody(Victim);
		return Body ? Body : Victim;
	}

	// This clock is linear through the last active frame. Recovery acceleration
	// starts later. Share the sweep rate with animation playback.
	float Duration(EAttack Move, float Frames)
	{
		return FMath::Max(0.f, Frames) / (Move == EAttack::TailHammerSweep ? 60.f * SweepRate : 60.f);
	}

	// Called on authority only. Prediction changes the pose and the requested
	// ground travel, never the victim position used for actual damage.
	FVector Track(ABelltailSerpentLord& Snake, const APawn& Body, EAttack Move,
		const FAimWindow& Window, float Previous, float Frame, const FBox& Arena)
	{
		const FVector Direct = Body.GetActorLocation();
		const float Begin = FMath::Max(Previous, float(Window.Begin));
		const float End = FMath::Min(Frame, float(Window.Lock));
		if (End <= Begin || (Arena.IsValid && !Arena.IsInsideOrOn(Direct))) return Direct;
		const FVector Origin = Snake.GetActorLocation();
		const float Remaining = Duration(Move, Window.Contact - Frame);
		FVector Point = MonsterSpellAim::PredictTargetPosition(&Snake, &Body, Remaining,
			FMath::Min(Window.MaxLead, 525.f * Remaining), Window.Strength);
		if ((Arena.IsValid && !Arena.IsInsideOrOn(Point)) ||
			(!Point.Equals(Direct, 1.) && !MonsterSpellAim::ClearSegment(&Snake, &Body, Origin, Point)))
			Point = Direct;
		const FVector Offset = Point - Origin;
		const float Turn = Window.DegreesPerSecond * Duration(Move, End - Begin);
		if (Offset.SizeSquared2D() > 1.)
		{
			const double DesiredYaw = Offset.Rotation().Yaw + Window.YawBias;
			Snake.SetActorRotation(FRotator(0, FMath::FixedTurn(Snake.GetActorRotation().Yaw, DesiredYaw, double(Turn)), 0));
		}
		if (Frame >= Window.Lock) Snake.ForceNetUpdate();
		return Point;
	}

	enum class EContact : uint8 { Bite, Lunge, Sweep, Slam, FirstFang, SecondFang, SweepDrop, RearDrop, Shriek };
	struct FStrike
	{
		EContact Kind;
		int32 First, Last;
		float DamageScale;
		FVector Impact = FVector::ZeroVector;
		float Core = 0.f, Radius = 0.f, Stun = 0.f;
	};

	TConstArrayView<FStrike> Strikes(EAttack Move)
	{
		// Authored drops only. The bell, idle rattles and the recovery drag cannot proc an impact.
		static const FStrike Bite[] = {{EContact::Bite,30,34,1.f}};
		// XY = centroid of the lowest 4 cm of the hammer on the contact frame.
		static const FStrike RushParts[] = {{EContact::Lunge,43,49,1.35f},
			{EContact::RearDrop,58,60,.56f,{-375,61,38},65.f,125.f,.40f}};
		static const FStrike SweepParts[] = {{EContact::Sweep,38,50,1.22f},
			{EContact::SweepDrop,63,65,.68f,{293,16,41},85.f,155.f,.45f}};
		static const FStrike SlamParts[] = {{EContact::Slam,80,82,1.62f,{286,-4,38},110.f,205.f,.75f},
			{EContact::FirstFang,106,113,1.f},{EContact::SecondFang,146,153,1.f}};
		static const FStrike Shriek[] = {{EContact::Shriek,BelltailShriek::First,BelltailShriek::Last,1.f}};
		switch (Move)
		{
		case EAttack::FangBite: return Bite;
		case EAttack::CoilLunge: return RushParts;
		case EAttack::TailHammerSweep: return SweepParts;
		case EAttack::TailGroundSlam: return SlamParts;
		case EAttack::SonicShriek: return Shriek;
		default: return {};
		}
	}

	struct FFangPair { FVector Left, Right; };

	TConstArrayView<FFangPair> Fangs(EContact Kind)
	{
		// V4/read_reach_ue.py: upper teeth in actor space from feet (cm).
		// Each 60 Hz track includes the sample immediately before its hit window.
		static const FFangPair Bite[] = {
			{{158,18,144},{157,35,142}},{{227,9,128},{226,26,126}},{{294,-2,103},{293,14,102}},
			{{322,-7,74},{322,9,74}},{{323,-7,67},{323,9,67}},{{323,-8,67},{323,9,67}}};
		static const FFangPair Lunge[] = {
			{{251,2,115},{251,18,113}},{{305,-8,115},{306,8,114}},{{347,-15,115},{348,2,115}},
			{{377,-13,117},{377,4,117}},{{389,-9,112},{389,7,112}},{{390,-7,107},{390,9,107}},
			{{390,-7,105},{390,9,105}},{{390,-8,105},{390,9,105}}};
		static const FFangPair FirstFang[] = {
			{{253,-14,109},{247,1,114}},{{267,-15,96},{262,-1,103}},{{277,-14,88},{272,0,96}},
			{{282,-13,84},{278,0,92}},{{285,-12,82},{281,1,91}},{{286,-11,82},{282,2,91}},
			{{285,-9,83},{281,4,92}},{{284,-4,85},{280,9,94}},{{282,4,87},{277,17,97}}};
		static const FFangPair SecondFang[] = {
			{{259,2,119},{262,18,120}},{{270,7,110},{273,24,109}},{{275,9,103},{279,25,101}},
			{{278,9,100},{282,25,97}},{{279,8,99},{283,24,96}},{{279,8,99},{283,23,96}},
			{{278,6,100},{283,21,96}},{{276,1,101},{281,17,98}},{{272,-8,104},{277,8,100}}};
		switch (Kind)
		{
		case EContact::Bite: return Bite;
		case EContact::Lunge: return Lunge;
		case EContact::FirstFang: return FirstFang;
		case EContact::SecondFang: return SecondFang;
		default: return {};
		}
	}

	bool InShriek(int32 First, int32 Last, const FVector& Local)
	{
		for (int32 I = First; I <= Last && I < int32(UE_ARRAY_COUNT(BelltailShriek::Mouth)); ++I)
		{
			const auto& M = BelltailShriek::Mouth[I];
			const FVector Direction = (Local - FVector(M.Forward, M.Right, 0)).GetSafeNormal2D();
			if ((Direction | FRotator(0, M.Yaw, 0).Vector()) >= .882948) return true; // 28 degrees
		}
		return false;
	}

	bool Intersects(const FStrike& Strike, int32 First, int32 Last, const FVector& Local, float Radius, float HalfHeight)
	{
		First -= Strike.First;
		Last -= Strike.First;
		if (Strike.Kind == EContact::Shriek)
			return InShriek(First, Last, Local);

		const FVector Axis(0,0,FMath::Max(0.f, HalfHeight - Radius));
		auto Touches = [&](const FVector& A, const FVector& B, float Size)
		{
			FVector P, Q;
			FMath::SegmentDistToSegmentSafe(A, B, Local-Axis, Local+Axis, P, Q);
			return FVector::DistSquared(P,Q) <= FMath::Square(Radius + Size);
		};
		if (Strike.Kind == EContact::Sweep)
		{
			static const FVector Hammer[] = {{43,351,114},{99,323,112},{164,282,109},{226,222,104},{270,155,98},{292,81,93},
				{292,0,88},{278,-56,86},{265,-95,86},{263,-115,87},{264,-128,88},{264,-137,88},{264,-142,88},{265,-144,87}};
			for (int32 I = First; I <= Last && I+1 < int32(UE_ARRAY_COUNT(Hammer)); ++I)
				if (Touches(Hammer[I], Hammer[I+1], 40.f)) return true;
			return false;
		}
		const auto Track = Fangs(Strike.Kind);
		for (int32 I = First; I <= Last && I+1 < Track.Num(); ++I)
		{
			if (Touches(Track[I].Left, Track[I+1].Left, 5.f) ||
				Touches(Track[I].Right, Track[I+1].Right, 5.f)) return true;
		}
		return false;
	}
}

bool ABelltailSerpentLord::IsAttack() const
{
	return Motion.Move == EMove::TailDrum || Belltail::Approach(Motion.Move).BaseRange > 0.f;
}

float ABelltailSerpentLord::GetMonsterStopRange() const
{
	// Let the slithering throat clear a standing player while staying inside
	// the shortest melee opener (310 cm). The actual body nodes stay intact.
	const auto* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr;
	return Contacts ? FMath::Max(288.f, Contacts->ComputeMinCombatStopRange(this, 6.f)) : 288.f;
}

float ABelltailSerpentLord::Reach(APawn* Candidate, EMove Attack, bool bTrigger) const
{
	const auto Drive = Belltail::Approach(Attack);
	// The moving tail can affect separation, never the length of the neck.
	// Distances include a standard 42 cm player. Account for larger mounts once.
	const float Extra = Attack == EMove::SonicShriek ? 0.f :
		FMath::Max(0.f, Belltail::BodyOf(Candidate)->GetSimpleCollisionRadius() - 42.f);
	const float Range = MonsterCombatTuning::AttackDistance(Drive.BaseRange) + Extra;
	if (!bTrigger) return Range;
	const float Start = Range - 35.f;
	if (Drive.MaxAdvance <= 0.f || !GetCharacterMovement()->IsMovingOnGround()) return Start;
	const auto* Status = Combat->ResolveStatusComponent();
	return Status && Status->BlocksMovement() ? Start : Start + Drive.MaxAdvance;
}

bool ABelltailSerpentLord::HasMonsterCloseSight(APawn* Candidate) const
{
	if (!IsValid(Candidate)) return false;
	const auto* Body = Belltail::BodyOf(Candidate);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BelltailSight), false, this);
	Q.AddIgnoredActor(Candidate);
	Q.AddIgnoredActor(Body);
	Candidate->ForEachAttachedActors([&Q](AActor* A) { Q.AddIgnoredActor(A); return true; });
	return !RangedAttackQuery::LineTraceTest(GetWorld(), this, GetActorLocation() + FVector(0,0,30),
		Body->GetActorLocation(), ECC_Visibility, Q);
}

void ABelltailSerpentLord::FaceMonsterCombatTarget(APawn* Candidate, float Dt)
{
	if (!HasAuthority() || !IsValid(Candidate) || IsMonsterDead() || IsAttack() || bApproaching || IsBellAction()) return;
	const FVector Delta = Belltail::BodyOf(Candidate)->GetActorLocation() - GetActorLocation();
	if (!Delta.IsNearlyZero())
		SetActorRotation(FRotator(0, FMath::FixedTurn(GetActorRotation().Yaw, Delta.Rotation().Yaw, 550. * Dt), 0));
}

EBelltailMove ABelltailSerpentLord::ChooseAttack(APawn* Candidate) const
{
	if (!HasAuthority() || IsMonsterBusy() || !MonsterTargeting::IsLivingOpponent(Candidate)) return EMove::Count;
	const double Now = Clock();
	if (Now < NextAttack) return EMove::Count;
	const APawn* Body = Belltail::BodyOf(Candidate);
	const FVector Aim = Body->GetActorLocation();
	if (Arena.IsValid && !Arena.IsInsideOrOn(Aim)) return EMove::Count;
	const FVector Delta = Aim - GetActorLocation();
	if (FMath::Abs(Delta.Z) > GetMonsterVerticalTolerance()) return EMove::Count;
	const double Dist = Delta.Size2D();
	if (Now >= NextDrum && Dist <= BelltailDrum::StartRange && GetCharacterMovement()->IsMovingOnGround() &&
		HasMonsterCloseSight(Candidate)) return EMove::TailDrum;
	const float LungeStart = Reach(Candidate, EMove::CoilLunge, true);
	const float ShriekStart = Reach(Candidate, EMove::SonicShriek, true);
	if (Dist > FMath::Max(LungeStart, ShriekStart)) return EMove::Count;
	// Cheap range forecast for the BT. The wind-up performs the collision-aware
	// prediction. A target running across the lane can also leave bite reach.
	const FVector Velocity = Body->GetVelocity().GetClampedToMaxSize2D(525.f);
	const float Retreat = FMath::Max(0.f, float(Velocity | Delta.GetSafeNormal2D()));
	auto AtContact = [&](EMove Move)
	{
		const auto Plan = Belltail::Approach(Move);
		return (Delta + Velocity * Belltail::Duration(Move, Plan.Aim.Contact)).Size2D();
	};
	const bool bLeavingBite = AtContact(EMove::FangBite) > Reach(Candidate, EMove::FangBite, false) - 6.f;
	const double LungeDistance = AtContact(EMove::CoilLunge);
	const double ShriekDistance = AtContact(EMove::SonicShriek);
	const bool bChase = bLeavingBite && LungeDistance > 410. && LungeDistance > Dist + 20.;
	EMove Choice = EMove::Count;
	// Also intercept runners leaving melee. Do not coil point-blank or
	// chase a player with a movement-blocked lunge.
	if ((Dist > 445. || (Dist >= 265. && bChase)) && Now >= NextLunge &&
		Dist <= LungeStart - .33f * Retreat && LungeStart > Reach(Candidate, EMove::CoilLunge, false) && LungeDistance >= 285.)
		Choice = EMove::CoilLunge;
	else if ((Dist > 365. || (Dist >= 265. && bChase)) && Now >= NextShriek &&
		Dist <= ShriekStart && ShriekDistance >= 360. && ShriekDistance <= Reach(Candidate, EMove::SonicShriek, false) - 10.f)
		Choice = EMove::SonicShriek;
	else
	{
		static constexpr EMove Pattern[] = {EMove::FangBite, EMove::TailHammerSweep, EMove::FangBite, EMove::TailGroundSlam};
		Choice = Dist < 230. ? EMove::FangBite : Pattern[MeleeIndex % UE_ARRAY_COUNT(Pattern)];
		// Keep the planted combo for nearby targets. Catch predictable drift
		// with the advancing hammer when either stationary opener would fall short.
		if (Dist >= 230. && ((bLeavingBite && Velocity.SizeSquared2D() > 100.) ||
			(Choice == EMove::TailGroundSlam && Retreat > 80.f)))
		{
			const auto Sweep = Belltail::Approach(EMove::TailHammerSweep);
			const float Start = Reach(Candidate, EMove::TailHammerSweep, true);
			const float Limit = Reach(Candidate, EMove::TailHammerSweep, false);
			const float Travel = Start > Limit ? Sweep.MaxAdvance + Sweep.ExtraTravel : 0.f;
			if (AtContact(EMove::TailHammerSweep) <= Limit + Travel - 10.f)
				Choice = EMove::TailHammerSweep;
			// When lunge and shriek are cooling down, the short bite can still
			// cover an ordinary retreat. Budget the existing planted bite step
			// along the committed axis only, never lateral movement or extra reach.
			else if (Retreat >= 80.f && Dist <= Reach(Candidate,EMove::FangBite,true) &&
			    GetCharacterMovement()->IsMovingOnGround() &&
			    (!Combat->ResolveStatusComponent() || !Combat->ResolveStatusComponent()->BlocksMovement()))
			{
			    const float Seconds=Belltail::Duration(EMove::FangBite,Belltail::Approach(EMove::FangBite).Aim.Contact);
			    const FVector Axis=Delta.GetSafeNormal2D();
			    const float Step=FMath::Min(Retreat*FMath::Max(0.f,Seconds-.08f),205.f);
			    if ((Arena.IsValid && !Arena.IsInsideOrOn(GetActorLocation()+Axis*(Step+68.f))) ||
			        (Delta+Velocity*Seconds-Axis*Step).Size2D()>Reach(Candidate,EMove::FangBite,false)-6.f)
			        return EMove::Count;
			    Choice=EMove::FangBite;
			}
			else if (Retreat < 80.f && Dist <= Reach(Candidate, EMove::TailGroundSlam, true))
				Choice = EMove::TailGroundSlam;
			else return EMove::Count;
		}
		if (Dist > Reach(Candidate, Choice, true)) Choice = EMove::Count;
	}
	return Choice != EMove::Count && HasMonsterCloseSight(Candidate) ? Choice : EMove::Count;
}

bool ABelltailSerpentLord::CanMonsterAttack(APawn* Candidate) const
{
	return ChooseAttack(Candidate) != EMove::Count;
}

bool ABelltailSerpentLord::TryStartMonsterAttack(APawn* Candidate)
{
	const EMove Choice = ChooseAttack(Candidate);
	if (Choice == EMove::Count) return false;
	if (Choice == EMove::TailDrum) return StartDrum(Candidate);
	StopTravel();
	AttackTarget = Candidate;
	if (Choice == EMove::CoilLunge) NextLunge = Clock() + 4.6;
	else if (Choice == EMove::SonicShriek) NextShriek = Clock() + 9.;
	else ++MeleeIndex;
	Enter(Choice);
	return true;
}

void ABelltailSerpentLord::AdvanceStrike(float Frame)
{
	const auto Drive = Belltail::Approach(Motion.Move);
	const int32 Lock = Drive.Aim.Lock;
	// The fang has no authored drive. Preserve arena bounds and let
	// coil, hammer, drum and shriek keep their own displacement curves.
	if(Motion.Move==EMove::FangBite && (!Arena.IsValid ||
	    Arena.IsInsideOrOn(GetActorLocation()+GetActorForwardVector()*68.f)))
	    MonsterMeleeSpacing::Beat(this,AttackTarget.Get(),LastFrame/60.f,Frame/60.f,
	        Drive.Aim.Contact/60.f,MonsterMeleeSpacing::EStep::Bite,0.f,288.f);
	if (LastFrame < Lock && MonsterTargeting::IsLivingOpponent(AttackTarget.Get()))
	{
		const APawn* Body = Belltail::BodyOf(AttackTarget.Get());
		const FVector Point = Belltail::Track(*this, *Body, Motion.Move, Drive.Aim, LastFrame, Frame, Arena);
		if (Frame >= Lock && Drive.MaxAdvance > 0.f && (!Arena.IsValid || Arena.IsInsideOrOn(Point)))
		{
			const FVector Forward = GetActorForwardVector();
			const float Lead = FMath::Clamp(float((Point - Body->GetActorLocation()) | Forward), 0.f, Drive.ExtraTravel);
			DriveDistance = FMath::Clamp(float((Point - GetActorLocation()) | Forward) - Drive.StandOff, 0.f, Drive.MaxAdvance + Lead);
		}
	}
	if (bDriveStopped || DriveDistance <= 0.f || Frame <= Lock || LastFrame >= Drive.DriveEnd) return;
	auto* Move = Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement());
	const auto* Status = Combat->ResolveStatusComponent();
	if (!Move || !Move->IsMovingOnGround() || (Status && Status->BlocksMovement()))
	{
		bDriveStopped = true;
		return;
	}
	const FVector Dir = GetActorForwardVector().GetSafeNormal2D();
	auto Curve = [&Drive](float F) { return FMath::SmoothStep(float(Drive.Aim.Lock),float(Drive.DriveEnd),F); };
	const float Requested = DriveDistance * (Curve(Frame) - Curve(LastFrame)) *
		FMath::Clamp(Move->GetMaxSpeed() / FMath::Max(1.f, Move->MaxWalkSpeed), 0.f, 1.f);
	if (Requested <= UE_SMALL_NUMBER) return;

	// A player who sidesteps is free to leave the committed lane. Keep the
	// stable torso clear of any intervening player, even if the target changes.
	const auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>();
	const float Front = Contacts ? Contacts->GetEnvelopeExtentAlongDir(this, Dir) : 158.f;
	float Remaining = Requested;
	auto ClampToPawn = [&](APawn* Pawn)
	{
		if (!MonsterTargeting::IsLivingOpponent(Pawn)) return;
		const APawn* Body = Belltail::BodyOf(Pawn);
		const FVector Delta = Body->GetActorLocation() - GetActorLocation();
		const float Along = float(Dir | Delta);
		if (Along <= 0.f || FMath::Abs(Delta.Z) > GetMonsterVerticalTolerance()) return;
		const float Radius = Body->GetSimpleCollisionRadius();
		if (FMath::Abs((Dir ^ Delta).Z) > Radius + 65.f) return;
		const float Stop = FMath::Max(Front + Radius + 22.f, Drive.StandOff - 54.f);
		Remaining = FMath::Min(Remaining, FMath::Max(0.f, Along - Stop));
	};
	for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		if (const auto* PC = It->Get()) ClampToPawn(PC->GetPawn());
	if (AttackTarget.IsValid() && !AttackTarget->IsPlayerControlled()) ClampToPawn(AttackTarget.Get());
	if (Remaining < Requested) bDriveStopped = true;
	const uint16 Serial = Motion.Serial;
	while (Remaining > UE_SMALL_NUMBER)
	{
		const float Step = FMath::Min(28.f, Remaining);
		const FVector Before = GetActorLocation();
		const FVector Goal = Before + Dir * Step;
		FFindFloorResult Support;
		Move->FindFloor(Goal, Support, false);
		if ((Arena.IsValid && !Arena.IsInsideOrOn(Goal)) || !Support.IsWalkableFloor() ||
			Support.GetDistanceToFloor() > Move->MaxStepHeight + 3.f)
		{
			bDriveStopped = true;
			break;
		}
		Move->MoveAlongFloor(Dir * 1100.f, Step / 1100.f);
		if (Motion.Serial != Serial || IsMonsterDead()) return;
		Move->bForceNextFloorCheck = true;
		if (((GetActorLocation() - Before) | Dir) < Step * .90 || !Move->IsMovingOnGround())
		{
			bDriveStopped = true;
			break;
		}
		Remaining -= Step;
	}
}

namespace Belltail
{
	bool GroundImpact(ABelltailSerpentLord& Snake, FVector& Center, const TArray<APawn*>& Opponents,
		FCollisionQueryParams& Q)
	{
		// A second victim must not act as cover for the first. Keep level geometry,
		// pillars and doors between the trunk, the strike point and each victim.
		for (APawn* Victim : Opponents)
		{
			if (!IsValid(Victim)) continue;
			Q.AddIgnoredActor(Victim);
			Q.AddIgnoredActor(BodyOf(Victim));
			Victim->ForEachAttachedActors([&Q](AActor* A) { Q.AddIgnoredActor(A); return true; });
		}
		UWorld* World = Snake.GetWorld();
		FHitResult Floor;
		const FVector Up = FVector::UpVector;
		if (!World->LineTraceSingleByChannel(Floor, Center + Up*35., Center - Up*94., ECC_Pawn, Q) ||
			!Snake.GetCharacterMovement()->IsWalkable(Floor)) return false;
		Center = Floor.ImpactPoint;
		return !RangedAttackQuery::LineTraceTest(World, &Snake, Snake.GetNavAgentLocation()+Up*90.,
			Center+Up*44., ECC_Visibility, Q);
	}

	void Recoil(const ABelltailSerpentLord& Snake, APawn* Victim, EContact Kind, const FVector& Center, float Weight)
	{
		auto* Player = Cast<AFPSGAMECharacter>(Victim);
		if (!Player || Player->ActorHasTag(TEXT("KnockbackImmune")) || Player->IsTraversing() ||
			UHorseRiderComponent::IsRiding(Player) || UFPSFurnitureRestComponent::IsResting(Player) ||
			UPlayerKnockdownComponent::IsKnockedDownOrPending(Player) || UPlayerKnockdownComponent::IsPinned(Player) ||
			USymbioticHeartGrabVictimComponent::IsGrabbed(Player) || UBoundCongregateCaptureComponent::IsCaptured(Player) ||
			UFleshHandPushComponent::IsActiveOn(Player)) return;
		auto* Move = Cast<UFPSCharacterMovementComponent>(Player->GetCharacterMovement());
		if (!Move || (!Move->IsMovingOnGround() && !Move->IsFalling())) return;
		const FVector Away = Player->GetActorLocation() - Snake.GetActorLocation();
		const float Range = float(Away.Size2D());
		const FVector Out = Away.GetSafeNormal2D(SMALL_NUMBER, Snake.GetActorForwardVector());
		const FVector Radial = (Player->GetActorLocation() - Center).GetSafeNormal2D(SMALL_NUMBER, Out);
		const FVector Side = Snake.GetActorRightVector();
		FVector Direction = Out;
		float Distance = 0.f;
		switch (Kind)
		{
		case EContact::Bite:
			Direction = Out - Side * .18;
			Distance = FMath::Clamp(426.f - Range, 84.f, 146.f);
			break;
		case EContact::Lunge:
			Distance = FMath::Clamp(525.f - Range, 118.f, 168.f);
			break;
		case EContact::Sweep:
			Direction = Out - Side * .82;
			Distance = 136.f;
			break;
		case EContact::Slam:
			// Keep central hits inside the next tooth path. Never pull a
			// player back in from the outer shockwave or after a dodge.
			Direction = Out + Radial * .38;
			Distance = FMath::Clamp(278.f - Range, 2.f, 66.f) * Weight;
			break;
		case EContact::FirstFang:
			Direction = Out - Side * .12;
			Distance = FMath::Clamp(288.f - Range, 2.f, 46.f);
			break;
		case EContact::SecondFang:
			Direction = Out + Side * .32;
			Distance = FMath::Clamp(475.f - Range, 112.f, 164.f);
			break;
		case EContact::SweepDrop:
		case EContact::RearDrop:
			Direction = Out + Radial * .85;
			Distance = (Kind == EContact::SweepDrop ? 95.f : 80.f) * Weight;
			break;
		case EContact::Shriek:
			Distance = FMath::Clamp(102.f - Range * .085f, 42.f, 82.f);
			break;
		}
		// Native swept displacement also records a single body/camera reaction;
		// its serial supersedes the generic next-tick fallback. No extra wall stun.
		Move->ApplyImpactPush(Direction.GetSafeNormal2D(), Distance, false);
	}
}

bool ABelltailSerpentLord::StartDrum(APawn* Candidate)
{
	// A planted cast cannot chase a new target or drag the wave up a wall.
	// Use the centre of the skinned bronze contact patch from attack.json.
	const FVector Feet = GetNavAgentLocation();
	FVector Origin = Feet + GetActorQuat().RotateVector(BelltailDrum::LocalPatch);
	TArray<APawn*> Nearby;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), Feet, 445.f, Nearby);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(BelltailDrumFloor), false, this);
	if ((Arena.IsValid && !Arena.IsInsideOrOn(Origin + FVector(0,0,50))) ||
		!Belltail::GroundImpact(*this, Origin, Nearby, Query) || FMath::Abs(Origin.Z - Feet.Z) > 25.)
	{
		NextDrum = Clock() + 1.;
		return false;
	}
	StopTravel();
	AttackTarget = Candidate;
	Enter(EMove::TailDrum);
	NextDrum = Motion.Start + BelltailDrum::Cooldown;
	Drum = FBelltailDrum();
	Drum.Serial = Motion.Serial;
	Drum.Origin = Origin;
	Drum.bHasBell = Bell.IsValid();
	if (Drum.bHasBell) Drum.BellCenter = Bell->GetActorLocation() + FVector(0,0,320);
	DrumBeat = 0;
	bDrumAddedAnchor = !ActorHasTag(TEXT("KnockbackImmune"));
	if (bDrumAddedAnchor) Tags.Add(TEXT("KnockbackImmune"));
	return true;
}

void ABelltailSerpentLord::ResolveAttack(float Frame)
{
	if (!HasAuthority()) return;
	const EMove Attack = Motion.Move;
	const uint16 Serial = Motion.Serial;
	AdvanceStrike(Frame);
	if (Serial != Motion.Serial || IsMonsterDead()) return;
	const int32 From = FMath::FloorToInt(LastFrame) + 1;
	const int32 To = FMath::FloorToInt(Frame);
	const auto Parts = Belltail::Strikes(Attack);
	// Process every crossed window in order, even if a server hitch skips a whole strike.
	for (int32 Part = 0; Part < Parts.Num(); ++Part)
	{
		const auto& Info = Parts[Part];
		// Turn only between contacts. Processing this here preserves the
		// original hammer/fang heading if a tick spans multiple phases.
		if (Attack == EMove::TailGroundSlam && Part > 0)
		{
			// The two fang midpoints are off-axis by -5.5 and +15.5 cm.
			static constexpr Belltail::FAimWindow Bites[] = {
				{87,99,109,.90f,92.f,145.f,1.1f}, {118,139,149,.90f,92.f,155.f,-3.2f}};
			const auto& Window = Bites[Part-1];
			if (LastFrame < Window.Lock && Frame > Window.Begin &&
				MonsterTargeting::IsLivingOpponent(AttackTarget.Get()) && HasMonsterCloseSight(AttackTarget.Get()))
				Belltail::Track(*this, *Belltail::BodyOf(AttackTarget.Get()), Attack, Window, LastFrame, Frame, Arena);
		}
		if (To < Info.First) break;
		// Sub-frame ticks still contribute their turn budget above. Damage
		// only consumes new 60 Hz samples, including on high-refresh hosts.
		if (From > To || From > Info.Last) continue;
		if (Part > 0 && From <= Info.First) HitSet.Reset();
		const int32 First = FMath::Max(Info.First, From);
		const int32 Last = FMath::Min(Info.Last, To);
		const bool bDrop = Info.Radius > 0.f;
		FVector Center = bDrop ? GetNavAgentLocation() + GetActorQuat().RotateVector(Info.Impact) : GetActorLocation();
		const float Search = bDrop ? Info.Radius + 80.f :
			MonsterCombatTuning::AttackDistance(Belltail::Approach(Attack).BaseRange) + 180.f;
		TArray<APawn*> Opponents;
		MonsterTargeting::GatherAreaOpponents(GetWorld(), Center, Search, Opponents);
		if (Opponents.IsEmpty()) continue;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(BelltailDrop), false, this);
		if (bDrop && !Belltail::GroundImpact(*this, Center, Opponents, Q)) continue;
		for (APawn* Victim : Opponents)
		{
			if (!MonsterTargeting::IsLivingOpponent(Victim) || HitSet.Contains(Victim)) continue;
			const APawn* Body = Belltail::BodyOf(Victim);
			const FVector Aim = Body->GetActorLocation();
			if (Arena.IsValid && !Arena.IsInsideOrOn(Aim)) continue;
			float Radius = 0.f, HH = 0.f;
			Body->GetSimpleCollisionCylinder(Radius, HH);
			float Weight = 1.f;
			if (bDrop)
			{
				const float Gap = FMath::Max(0.f, float(FVector::Dist2D(Aim, Center)) - Radius);
				if (Gap > Info.Radius || FMath::Abs(Aim.Z - HH - Center.Z) > 70.) continue;
				if (RangedAttackQuery::LineTraceTest(GetWorld(), this, Center+FVector(0,0,44),
					Aim-FVector(0,0,HH*.35f), ECC_Visibility, Q)) continue;
				Weight = 1.f - .45f * FMath::SmoothStep(Info.Core, Info.Radius, Gap);
			}
			else
			{
				if (FMath::Abs(Aim.Z - GetActorLocation().Z) > GetMonsterVerticalTolerance() ||
					FVector::Dist2D(Aim, GetActorLocation()) > Reach(Victim, Attack, false)) continue;
				const FVector Local = GetActorQuat().UnrotateVector(Aim - GetNavAgentLocation());
				// Leave the outer movement clearance out of direct contacts.
				// Keep the capsule axis and the full ground-shockwave profile.
				if (Body->IsA<AFPSGAMECharacter>() && Attack != EMove::SonicShriek)
				{
					const float Inset = FMath::Min(10.f, Radius * .25f);
					Radius -= Inset;
					HH -= Inset;
				}
				if (!Belltail::Intersects(Info, First, Last, Local, Radius, HH) || !HasMonsterCloseSight(Victim)) continue;
			}
			HitSet.Add(Victim);
			const auto* HP = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
			const auto* Player = Cast<AFPSGAMECharacter>(Victim);
			if ((HP && HP->IsInvulnerable()) || (Player && Player->IsDodging())) continue;
			const bool bRanged = Attack == EMove::SonicShriek;
			const float Raw = MonsterDamageBalance::Limit((bRanged ? MagicAttack : PhysicalAttack) * Info.DamageScale, 95.f) * Weight;
			const float Applied = UGameplayStatics::ApplyDamage(Victim, Raw, GetController(), this,
				bRanged ? UEnemyRangedDamage::StaticClass() : UEnemyMeleeDamage::StaticClass());
			if (IsMonsterDead() || Motion.Serial != Serial) return;
			if (Applied <= 0.f || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
			if (bRanged && Player)
			{
				if (auto* PC = Cast<AFPSGAMEPlayerController>(Victim->GetController()))
					PC->ClientBelltailShriekImpact(this, Victim, Clock());
			}
			if (bDrop)
			{
				if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim))
					Status->AddStun(Info.Stun);
				if (IsMonsterDead() || Motion.Serial != Serial) return;
			}
			Belltail::Recoil(*this, Victim, Info.Kind, Center, Weight);
		}
	}
}
