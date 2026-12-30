#include "BelltailSerpentLord.h"
#include "BelltailV51Strikes.h"
#include "BelltailHammerAxis.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterComboContact.h"
#include "HAL/IConsoleManager.h"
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
	static TAutoConsoleVariable<int32> TraceDoubleBite(TEXT("fps.Belltail.TraceDoubleBite"),0,
		TEXT("Log server slam/bite samples, spacing, rejection and accepted health loss."));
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
		case EAttack::FangBite:        return {{0,17,26,.92f,100.f,500.f},17,238.f,0.f,0.f,0.f};
		case EAttack::CoilLunge:       return {{0,14,39,.96f,210.f,440.f},35,282.f,260.f,382.f,210.f};
		case EAttack::TailHammerSweep: return {{0,23,40,.88f,112.f,420.f},34,240.f,40.f,292.f,90.f};
		case EAttack::TailGroundSlam:  return {{0,54,70,.88f,150.f,245.f},54,230.f,0.f,0.f,0.f};
		case EAttack::SonicShriek:     return {{0,BelltailShriek::LockFrame,BelltailShriek::First,.90f,124.f,288.f},
			BelltailShriek::LockFrame,BelltailShriek::BaseReach,0.f,0.f,0.f};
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
		const float Rate = Move == EAttack::TailHammerSweep ? SweepRate :
			Move == EAttack::SonicShriek ? BelltailShriek::Rate : 1.f;
		return FMath::Max(0.f,Frames)/(60.f*Rate);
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
			// Ease small corrections while preserving the exact lock frame and turn budget.
			const double Gap = FMath::Abs(FMath::FindDeltaAngleDegrees(Snake.GetActorRotation().Yaw, DesiredYaw));
			const double Ease = End >= Window.Lock ? 1. : 1. - FMath::Exp(-19. * Duration(Move,End-Begin));
			const double Step = FMath::Min(double(Turn),Gap*Ease);
			Snake.SetActorRotation(FRotator(0, FMath::FixedTurn(Snake.GetActorRotation().Yaw, DesiredYaw, Step), 0));
		}
		if (Frame >= Window.Lock) Snake.ForceNetUpdate();
		return Point;
	}

	enum class EContact : uint8 { Bite, Lunge, Sweep, Slam, FirstFang, SecondFang, SweepDrop, RearDrop, Shriek };

	// Share the same forward travel budget between attack selection and
	// execution. A slow may already affect MaxWalkSpeed, so never apply twice.
	float DriveScale(const ABelltailSerpentLord& Snake)
	{
		const auto* Move=Snake.GetCharacterMovement();
		if (!Move || !Move->IsMovingOnGround()) return 0.f;
		const auto* Status=Snake.Combat->ResolveStatusComponent();
		if (Status && (Status->BlocksMovement() || Status->IsStunned() || Status->IsFrozen() || Status->IsPetrified())) return 0.f;
		const float Speed=Move->GetMaxSpeed()/FMath::Max(1.f,Move->MaxWalkSpeed);
		return FMath::Clamp(FMath::Min(Speed,Status ? Status->MovementMultiplier() : 1.f),0.f,1.f);
	}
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
		static const FStrike Bite[] = {{EContact::Bite,24,28,1.00f}};
		// XY = centroid of the lowest 4 cm of the hammer on the contact frame.
		static const FStrike RushParts[] = {{EContact::Lunge,36,42,1.35f},
			{EContact::RearDrop,51,53,.55f,BelltailV51::RearDrop,65.f,125.f,.40f}};
		static const FStrike SweepParts[] = {{EContact::Sweep,35,47,1.20f},
			{EContact::SweepDrop,60,62,.65f,BelltailV51::SweepDrop,85.f,155.f,.45f}};
		static const FStrike SlamParts[] = {{EContact::Slam,70,72,1.60f,BelltailV51::SlamDrop,110.f,205.f,.75f},
			{EContact::FirstFang,96,103,.85f},{EContact::SecondFang,136,143,.85f}};
		static const FStrike Shriek[] = {{EContact::Shriek,BelltailShriek::First,BelltailShriek::End,1.05f}};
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

	using BelltailV51::FFangPair;

	TConstArrayView<FFangPair> Fangs(EContact Kind)
	{
		// Each V5.1 track starts one sample before its active window.
		static_assert(UE_ARRAY_COUNT(BelltailV51::Bite)==6 && UE_ARRAY_COUNT(BelltailV51::Lunge)==8);
		static_assert(UE_ARRAY_COUNT(BelltailV51::FirstFang)==9 && UE_ARRAY_COUNT(BelltailV51::SecondFang)==9);
		switch (Kind)
		{
		case EContact::Bite: return BelltailV51::Bite;
		case EContact::Lunge: return BelltailV51::Lunge;
		case EContact::FirstFang: return BelltailV51::FirstFang;
		case EContact::SecondFang: return BelltailV51::SecondFang;
		default: return {};
		}
	}

	// Only the travelled band counts. Two lobes can cross the same player; HitSet
	// owns that player's single result, including a well-timed dodge.
	bool CrossedRoar(const ABelltailSerpentLord& Snake,const FBelltailRoar& CastPose,APawn* Victim,
		const APawn* Body,int32 From,int32 To,float Radius,float HalfHeight,FVector& Source,int32& ContactFrame)
	{
		using namespace BelltailShriek;
		const FRotator Facing(0,FRotator::DecompressAxisFromShort(CastPose.Yaw),0);
		const FVector Aim=Body->GetActorLocation();
		const FVector Local=Facing.UnrotateVector(Aim-CastPose.Feet);
		for (int32 Release : Launch)
		{
			if (To<Release || From>Release+FlightFrames) continue;
			const FMouth& Jaw=BelltailShriek::Pose(Release);
			const FVector Lip(Jaw.Forward,Jaw.Right,Jaw.Height);
			const FVector Delta=Local-Lip;
			const double Distance=Delta.Size2D();
			const float Near=From<=Release ? 0.f : BelltailShriek::Radius(float(From-1-Release));
			const float Far=BelltailShriek::Radius(float(FMath::Min(To-Release,FlightFrames)));
			if (Distance-Radius>Far || Distance+Radius<Near) continue;
			const FVector Axis=FRotator(0,Jaw.Yaw,0).Vector();
			// Intersect the capsule footprint with the actual annular sector.
			// Outside the sector, only the chord cut by its nearest edge can hit.
			// A centre-only cone test used to discard visible grazing contacts.
			const double Forward=Delta|Axis;
			double EnterRadius=Distance-Radius;
			if (Forward<Distance*CosHalfAngle)
			{
				const double Side=FMath::Abs((Axis^Delta).Z);
				const double Along=Forward*CosHalfAngle+Side*SinHalfAngle;
				const double Across=Side*CosHalfAngle-Forward*SinHalfAngle;
				const double ChordSq=double(Radius)*Radius-Across*Across;
				if (ChordSq<0.) continue;
				const double HalfChord=FMath::Sqrt(ChordSq);
				EnterRadius=Along-HalfChord;
				if (Along+HalfChord<Near || EnterRadius>Far) continue;
			}
			const double High=FMath::Min(122.,34.+Distance*.34);
			if (Delta.Z-HalfHeight>High || Delta.Z+HalfHeight < -Jaw.Height) continue;
			FCollisionQueryParams Query(SCENE_QUERY_STAT(BelltailRoarCover),false,&Snake);
			Query.AddIgnoredActor(Body);
			Query.AddIgnoredActor(Victim);
			Victim->ForEachAttachedActors([&Query](AActor* A){Query.AddIgnoredActor(A);return true;});
			const FVector At=FVector(CastPose.Feet)+Facing.RotateVector(Lip);
			if (RangedAttackQuery::LineTraceTest(Snake.GetWorld(),&Snake,At,Aim,ECC_Visibility,Query)) continue;
			Source=At;
			// Age the local pressure response from the first crossed sample,
			// including when a single server tick advances several frames.
			const int32 Offset=FMath::CeilToInt(float(EnterRadius-BelltailShriek::Radius(0.f))/CmPerFrame);
			ContactFrame=FMath::Clamp(Release+Offset,FMath::Max(Release,From),FMath::Min(Release+FlightFrames,To));
			return true;
		}
		return false;
	}

	bool Intersects(const FStrike& Strike, int32 First, int32 Last, const FVector& Local,
		float Radius, float HalfHeight, int32& ContactFrame)
	{
		First -= Strike.First;
		Last -= Strike.First;

		const FVector Axis(0,0,FMath::Max(0.f, HalfHeight - Radius));
		auto Touches = [&](const FVector& A, const FVector& B, float Size)
		{
			FVector P, Q;
			FMath::SegmentDistToSegmentSafe(A, B, Local-Axis, Local+Axis, P, Q);
			return FVector::DistSquared(P,Q) <= FMath::Square(Radius + Size);
		};
		if (Strike.Kind == EContact::Sweep)
		{
			using BelltailV51::Hammer;
			using BelltailV51::HalfHammer;
			static_assert(UE_ARRAY_COUNT(Hammer)==14 && UE_ARRAY_COUNT(HalfHammer)==UE_ARRAY_COUNT(Hammer));
			for (int32 I = First; I <= Last && I+1 < int32(UE_ARRAY_COUNT(Hammer)); ++I)
			{
				// Preserve the studded waist. Two smaller sweeps cover the socket
				// and bronze crown inside the actual 83 cm casting, not its shaft.
				const auto Lobe=[&](double Offset,float Size)
				{
					return Touches(Hammer[I]+HalfHammer[I]*Offset,Hammer[I+1]+HalfHammer[I+1]*Offset,Size);
				};
				if (!Lobe(0.,40.f) && !Lobe(.50,20.5f) && !Lobe(-.56,18.f)) continue;
				ContactFrame = Strike.First + I;
				return true;
			}
			return false;
		}
		const auto Track = Fangs(Strike.Kind);
		for (int32 I = First; I <= Last && I+1 < Track.Num(); ++I)
		{
			if (Touches(Track[I].Left, Track[I+1].Left, 5.f) ||
				Touches(Track[I].Right, Track[I+1].Right, 5.f))
			{
				ContactFrame = Strike.First + I;
				return true;
			}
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
	return Drive.MaxAdvance<=0.f ? Start : Start+Drive.MaxAdvance*Belltail::DriveScale(*this);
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
	if (!HasAuthority() || !IsValid(Candidate) || IsMonsterBusy()) return;
	const FVector Delta = Belltail::BodyOf(Candidate)->GetActorLocation() - GetActorLocation();
	if (Delta.SizeSquared2D() < 1.) return;
	const double Goal = Delta.Rotation().Yaw;
	const double Gap = FMath::Abs(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw,Goal));
	const double Step = FMath::Min(360.*Dt,Gap*(1.-FMath::Exp(-12.*Dt)));
	SetActorRotation(FRotator(0,FMath::FixedTurn(GetActorRotation().Yaw,Goal,Step),0));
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
	const float AdvanceScale=Belltail::DriveScale(*this);
	const auto LungePlan=Belltail::Approach(EMove::CoilLunge);
	const float LungeTravel=AdvanceScale*(LungePlan.MaxAdvance+FMath::Min(LungePlan.ExtraTravel,
		Retreat*Belltail::Duration(EMove::CoilLunge,LungePlan.Aim.Contact-LungePlan.Aim.Lock)*LungePlan.Aim.Strength));
	// Include time of flight in the range forecast, not in the animation wind-up.
	const float Flight = float(FMath::Max(0.,Dist-BelltailShriek::Pose(BelltailShriek::First).Forward))/BelltailShriek::CmPerFrame;
	const double ShriekDistance = (Delta+Velocity*Belltail::Duration(EMove::SonicShriek,
		BelltailShriek::First+Flight)).Size2D();
	const bool bChase = bLeavingBite && LungeDistance > 410. && LungeDistance > Dist + 20.;
	EMove Choice = EMove::Count;
	// Also intercept runners leaving melee. Do not coil point-blank or
	// chase a player with a movement-blocked lunge.
	if ((Dist > 445. || (Dist >= 265. && bChase)) && Now >= NextLunge &&
		Dist <= LungeStart - .33f * Retreat && LungeStart > Reach(Candidate, EMove::CoilLunge, false) && LungeDistance >= 285. &&
		LungeDistance<=Reach(Candidate,EMove::CoilLunge,false)+LungeTravel)
		Choice = EMove::CoilLunge;
	else if ((Dist > 365. || (Dist >= 265. && bChase)) && Now >= NextShriek &&
		Dist <= ShriekStart && ShriekDistance >= 360. && ShriekDistance <= Reach(Candidate, EMove::SonicShriek, false) - 10.f)
		Choice = EMove::SonicShriek;
	else
	{
		static constexpr EMove Pattern[] = {EMove::FangBite, EMove::TailHammerSweep, EMove::FangBite, EMove::TailGroundSlam};
		Choice = Dist < 230. ? EMove::FangBite : Pattern[MeleeIndex % UE_ARRAY_COUNT(Pattern)];
		// Break the point-blank bite loop with the hammer's real ground patch.
		// A crossing target at the weapon's radius is a better sweep than a stationary combo.
		const double Across = FMath::Abs((Delta.GetSafeNormal2D() ^ Velocity).Z);
		if (Dist < 230. && LastMelee == EMove::FangBite && Retreat < 80.f &&
			AtContact(EMove::TailGroundSlam) <= Reach(Candidate,EMove::TailGroundSlam,false) &&
			GetCharacterMovement()->IsMovingOnGround())
			Choice = EMove::TailGroundSlam;
		else if (Dist >= 230. && Across > 145. && LastMelee != EMove::TailHammerSweep &&
			Dist <= Reach(Candidate,EMove::TailHammerSweep,true))
			Choice = EMove::TailHammerSweep;
		// Keep the planted combo for nearby targets. Catch predictable drift
		// with the advancing hammer when either stationary opener would fall short.
		if (Dist >= 230. && ((bLeavingBite && Velocity.SizeSquared2D() > 100.) ||
			(Choice == EMove::TailGroundSlam && Retreat > 80.f)))
		{
			const auto Sweep = Belltail::Approach(EMove::TailHammerSweep);
			const float Start = Reach(Candidate, EMove::TailHammerSweep, true);
			const float Limit = Reach(Candidate, EMove::TailHammerSweep, false);
			const float Travel = AdvanceScale*(Sweep.MaxAdvance+FMath::Min(Sweep.ExtraTravel,
				Retreat*Belltail::Duration(EMove::TailHammerSweep,Sweep.Aim.Contact-Sweep.Aim.Lock)*Sweep.Aim.Strength));
			if (Dist<=Start && AtContact(EMove::TailHammerSweep) <= Limit + Travel - 10.f)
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
			    const float Step=FMath::Min(Retreat*FMath::Max(0.f,Seconds-.08f),205.f*AdvanceScale);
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
	else
	{
		LastMelee = Choice;
		++MeleeIndex;
	}
	Enter(Choice);
	return true;
}

void ABelltailSerpentLord::AdvanceStrike(float Frame)
{
	const uint16 InitialSerial=Motion.Serial;
	const auto Drive = Belltail::Approach(Motion.Move);
	const int32 Lock = Drive.Aim.Lock;
	// The fang has no authored drive. Preserve arena bounds and let
	// coil, hammer, drum and shriek keep their own displacement curves.
	if(Motion.Move==EMove::FangBite && (!Arena.IsValid ||
	    Arena.IsInsideOrOn(GetActorLocation()+GetActorForwardVector()*68.f)))
	    MonsterMeleeSpacing::Beat(this,AttackTarget.Get(),LastFrame/60.f,Frame/60.f,
	        Drive.Aim.Contact/60.f,MonsterMeleeSpacing::EStep::Bite,0.f,288.f);
	if (Motion.Serial!=InitialSerial || IsMonsterDead()) return;
	if (LastFrame < Lock && MonsterTargeting::IsLivingOpponent(AttackTarget.Get()))
	{
		const APawn* Body = Belltail::BodyOf(AttackTarget.Get());
		const FVector Point = Belltail::Track(*this, *Body, Motion.Move, Drive.Aim, LastFrame, Frame, Arena);
		if (Motion.Serial!=InitialSerial || IsMonsterDead() || !IsValid(Body)) return;
		if (Frame >= Lock && Drive.MaxAdvance > 0.f && (!Arena.IsValid || Arena.IsInsideOrOn(Point)))
		{
			const FVector Forward = GetActorForwardVector();
			const float Lead = FMath::Clamp(float((Point - Body->GetActorLocation()) | Forward), 0.f, Drive.ExtraTravel);
			DriveDistance = FMath::Clamp(float((Point - GetActorLocation()) | Forward) - Drive.StandOff, 0.f, Drive.MaxAdvance + Lead);
		}
	}
	if (bDriveStopped || DriveDistance <= 0.f || Frame <= Lock || LastFrame >= Drive.DriveEnd) return;
	auto* Move = Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement());
	const float Scale=Belltail::DriveScale(*this);
	if (!Move || Scale<=UE_SMALL_NUMBER)
	{
		bDriveStopped = true;
		return;
	}
	const FVector Dir = GetActorForwardVector().GetSafeNormal2D();
	auto Curve = [&Drive](float F) { return FMath::SmoothStep(float(Drive.Aim.Lock),float(Drive.DriveEnd),F); };
	const float Requested = DriveDistance * (Curve(Frame) - Curve(LastFrame)) * Scale;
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
	// A temporary player clearance limit consumes this slice only. A target
	// that keeps retreating can be followed until the authored plant frame.
	// Never bank the blocked distance or push through a bystander.
	const uint16 Serial = Motion.Serial;
	while (Remaining > UE_SMALL_NUMBER)
	{
		const float Desired = FMath::Min(28.f, Remaining);
		const float Step = Contacts ? Contacts->ClampMeleeLungeDelta(this,AttackTarget.Get(),Dir,Desired,22.f) : Desired;
		if (Step<=UE_SMALL_NUMBER) break;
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
		if (Step<Desired) break;
	}
	if (bDriveStopped || Frame>=Drive.DriveEnd) ForceNetUpdate();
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
			Direction = Radial;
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
	// V5 local patch comes from the bronze vertices at all ten landings.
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
	if (Arena.IsValid)
	{
		Drum.RoomMin = Arena.Min;
		Drum.RoomMax = Arena.Max;
	}
	Drum.bHasBell = Bell.IsValid();
	Drum.TargetBell = Bell.Get();
	if (Drum.bHasBell) Drum.BellCenter = Bell->GetActorLocation() + FVector(0,0,379);
	DrumBeat = 0;
	SampleDrumPlayers();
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
	if (Attack==EMove::SonicShriek && LastFrame<BelltailShriek::LockFrame && Frame>=BelltailShriek::LockFrame)
	{
		Roar.Serial=Serial;
		Roar.Started=Motion.Start;
		Roar.Feet=GetNavAgentLocation();
		Roar.Yaw=FRotator::CompressAxisToShort(GetActorRotation().Yaw);
		if (Arena.IsValid)
		{
			Roar.RoomMin=Arena.Min;
			Roar.RoomMax=Arena.Max;
		}
		ForceNetUpdate();
	}
	const int32 From = FMath::FloorToInt(LastFrame) + 1;
	const int32 To = FMath::FloorToInt(Frame);
	const auto Parts = Belltail::Strikes(Attack);
	// Process every crossed window in order, even if a server hitch skips a whole strike.
	for (int32 Part = 0; Part < Parts.Num(); ++Part)
	{
		const auto& Info = Parts[Part];
		// Resolve the previous contact before advancing the next wind-up,
		// even if a single authority tick crosses both phases.
		if (Attack == EMove::TailGroundSlam && Part > 0)
		{
			// The two fang midpoints are off-axis by -5.5 and +15.5 cm.
			static constexpr Belltail::FAimWindow Bites[] = {
				{77,89,99,.90f,92.f,145.f,1.1f}, {108,129,139,.90f,92.f,155.f,-3.2f}};
			const auto& Window = Bites[Part-1];
			// The shock can reach far beyond the 286/284 cm fang trajectories.
			// Track and close each gap independently, then plant one sample
			// before the teeth sweep. No extra step during contact or recovery.
			const float Plant=float(Info.First-1);
			APawn* Victim=AttackTarget.Get();
			if (LastFrame<Plant && Frame>Window.Begin && MonsterTargeting::IsLivingOpponent(Victim) &&
				HasMonsterCloseSight(Victim))
			{
				const APawn* Body=Belltail::BodyOf(Victim);
				if (LastFrame<Window.Lock)
					Belltail::Track(*this,*Body,Attack,Window,LastFrame,Frame,Arena);
				if (Serial!=Motion.Serial || IsMonsterDead() || !IsValid(Body)) return;
				const float Before=FMath::Max(0.f,LastFrame-Window.Begin)/60.f;
				const float StopAt=(Plant-Window.Begin)/60.f;
				const float Now=FMath::Min(StopAt,(Frame-Window.Begin)/60.f);
				// The common swept step caps a movement slice at 125 ms. Keep
				// its entire forward path inside the room and retain sight checks.
				const FVector Limit=GetActorLocation()+GetActorForwardVector()*(FMath::Min(.125f,Now-Before)*540.f);
				if (Body==Victim && (!Arena.IsValid ||
					(Arena.IsInsideOrOn(Body->GetActorLocation()) && Arena.IsInsideOrOn(Limit))))
				{
					MonsterMeleeSpacing::WindupStep(this,Victim,Before,Now,StopAt,
						GetMonsterStopRange(),Part==1 ? 132.f : 108.f,0.f,22.f);
					if (Serial!=Motion.Serial || IsMonsterDead()) return;
					if (Frame>=Plant) ForceNetUpdate();
				}
			}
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
		if (Attack==EMove::SonicShriek) Center=Roar.Feet;
		const float Search = bDrop ? Info.Radius + 80.f :
			MonsterCombatTuning::AttackDistance(Belltail::Approach(Attack).BaseRange) + 180.f;
		TArray<APawn*> Opponents;
		MonsterTargeting::GatherAreaOpponents(GetWorld(), Center, Search, Opponents);
		const bool bTraceCombo=Attack==EMove::TailGroundSlam && Belltail::TraceDoubleBite.GetValueOnGameThread()!=0;
		if (bTraceCombo && First==Info.First)
		{
			const APawn* Focus=AttackTarget.Get();
			UE_LOG(LogTemp,Display,TEXT("BelltailCombo %s serial=%u part=%d frames=%d-%d focus=%s range=%.1f candidates=%d"),
				*GetName(),uint32(Serial),Part,Info.First,Info.Last,*GetNameSafe(Focus),
				Focus ? FVector::Dist2D(GetActorLocation(),Focus->GetActorLocation()) : -1.,Opponents.Num());
		}
		FCollisionQueryParams Q(SCENE_QUERY_STAT(BelltailDrop), false, this);
		if (bDrop && !Belltail::GroundImpact(*this, Center, Opponents, Q)) continue;
		// A real floor contact survives a miss or parry. It cannot depend on victim count.
		if (bDrop) EmitPartImpact(Part, First, true, Center);
		int32 Earliest = MAX_int32;
		FVector HitLocation = FVector::ZeroVector;
		for (APawn* Victim : Opponents)
		{
			if (!MonsterTargeting::IsLivingOpponent(Victim) || HitSet.Contains(Victim)) continue;
			const APawn* Body = Belltail::BodyOf(Victim);
			if (!IsValid(Body)) continue;
			const FVector Aim = Body->GetActorLocation();
			if (Arena.IsValid && !Arena.IsInsideOrOn(Aim)) continue;
			float Radius = 0.f, HH = 0.f;
			Body->GetSimpleCollisionCylinder(Radius, HH);
			float Weight = 1.f;
			FVector ContactOrigin=Center;
			int32 ContactFrame = First;
			if (bDrop)
			{
				const float Gap = FMath::Max(0.f, float(FVector::Dist2D(Aim, Center)) - Radius);
				if (Gap > Info.Radius || FMath::Abs(Aim.Z - HH - Center.Z) > 70.) continue;
				if (RangedAttackQuery::LineTraceTest(GetWorld(), this, Center+FVector(0,0,44),
					Aim-FVector(0,0,HH*.35f), ECC_Visibility, Q)) continue;
				Weight = 1.f - .45f * FMath::SmoothStep(Info.Core, Info.Radius, Gap);
			}
			else if (Attack==EMove::SonicShriek)
			{
				if (Roar.Serial!=Serial || Roar.Started!=Motion.Start ||
					FMath::Abs(Aim.Z-GetActorLocation().Z)>GetMonsterVerticalTolerance() ||
					FVector::Dist2D(Aim,Roar.Feet)>Reach(Victim,Attack,false) ||
					!Belltail::CrossedRoar(*this,Roar,Victim,Body,First,Last,Radius,HH,ContactOrigin,ContactFrame) ||
					!HasMonsterCloseSight(Victim)) continue;
			}
			else
			{
				// GatherAreaOpponents already bounds the search. The actual swept
				// teeth/hammer determine reach. The attack selection distance must
				// not truncate a visible tip just outside a centre-distance gate.
				if (FMath::Abs(Aim.Z - GetActorLocation().Z) > GetMonsterVerticalTolerance())
				{
					UE_CLOG(bTraceCombo,LogTemp,Display,TEXT("BelltailCombo serial=%u part=%d target=%s sample=%d height"),
						uint32(Serial),Part,*GetNameSafe(Victim),Last);
					continue;
				}
				const FVector Local = GetActorQuat().UnrotateVector(Aim - GetNavAgentLocation());
				// Leave the outer movement clearance out of direct contacts.
				// Keep the capsule axis and the full ground-shockwave profile.
				if (Body->IsA<AFPSGAMECharacter>() && Attack != EMove::SonicShriek)
				{
					const float Inset = FMath::Min(10.f, Radius * .25f);
					Radius -= Inset;
					HH -= Inset;
				}
				const bool bTouch=Belltail::Intersects(Info,First,Last,Local,Radius,HH,ContactFrame);
				if (!bTouch || !HasMonsterCloseSight(Victim))
				{
					UE_CLOG(bTraceCombo,LogTemp,Display,TEXT("BelltailCombo serial=%u part=%d target=%s samples=%d-%d local=%s %s"),
						uint32(Serial),Part,*GetNameSafe(Victim),First,Last,*Local.ToCompactString(),
						bTouch ? TEXT("occluded") : TEXT("miss"));
					continue;
				}
			}
			HitSet.Add(Victim);
			const auto* HP = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
			const auto* Player = Cast<AFPSGAMECharacter>(Victim);
			if ((HP && HP->IsInvulnerable()) || (Player && Player->IsDodging()))
			{
				UE_CLOG(bTraceCombo,LogTemp,Display,TEXT("BelltailCombo serial=%u part=%d target=%s frame=%d immune_or_dodge"),
					uint32(Serial),Part,*GetNameSafe(Victim),ContactFrame);
				continue;
			}
			const bool bRanged = Attack == EMove::SonicShriek;
			const float HealthBefore = HP ? HP->Health : 0.f;
			const float Raw = MonsterDamageBalance::Limit((bRanged ? MagicAttack : PhysicalAttack) * Info.DamageScale, 95.f) * Weight;
			// Intermediate hits already have a short, authored recoil. Suppress
			// only the generic delayed shove, keeping melee guard and mitigation.
			const bool bLink=Info.Kind==Belltail::EContact::Slam || Info.Kind==Belltail::EContact::FirstFang;
			const float Applied = UGameplayStatics::ApplyDamage(Victim, Raw, GetController(), this,
				bRanged ? UEnemyRangedDamage::StaticClass() : bLink ? UMonsterComboContact::StaticClass() : UEnemyMeleeDamage::StaticClass());
			UE_CLOG(bTraceCombo,LogTemp,Display,TEXT("BelltailCombo serial=%u part=%d target=%s frame=%d raw=%.1f applied=%.1f hpLoss=%.1f"),
				uint32(Serial),Part,*GetNameSafe(Victim),ContactFrame,Raw,Applied,HP ? HealthBefore-HP->Health : -1.f);
			if (IsMonsterDead() || Motion.Serial != Serial) return;
			// Player TakeDamage returns the actual health receipt before on-hit
			// healing. A same-frame heal must not erase an accepted hit.
			if (!IsValid(Victim) || Applied<=0.f || (!Player && IsValid(HP) && HP->Health>=HealthBefore)) continue;
			if (!bDrop && !bRanged && ContactFrame < Earliest)
			{
				Earliest = ContactFrame;
				HitLocation = Aim;
			}
			if (!MonsterTargeting::IsLivingOpponent(Victim)) continue;
			if (bRanged)
			{
				// Only an accepted, nonlethal hit can cripple. HitSet is shared by
				// the four fronts. The status replica owns the slow and its deadline.
				if (auto* Status=UCombatStatusFormula::GetOrAdd(Victim))
					Status->AddCripple(BelltailShriek::CrippleSeconds);
				if (IsMonsterDead() || Motion.Serial != Serial) return;
				if (Player)
					if (auto* PC = Cast<AFPSGAMEPlayerController>(Victim->GetController()))
						PC->ClientBelltailShriekImpact(this, Victim, Motion.Start+Belltail::Duration(Attack,ContactFrame));
			}
			if (bDrop)
			{
				ApplyGroundStun(Victim,Info.Stun,Applied,1);
				if (IsMonsterDead() || Motion.Serial != Serial) return;
			}
			Belltail::Recoil(*this, Victim, Info.Kind, ContactOrigin, Weight);
		}
		// A sweep can cross multiple victims in a tick. Use chronological contact,
		// independent of the order returned by the overlap query.
		if (Serial != Motion.Serial || IsMonsterDead()) return;
		if (Earliest != MAX_int32) EmitPartImpact(Part, Earliest, false, HitLocation);
	}
}
