#include "BelltailDrum.h"
#include "BelltailSerpentLord.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "MonsterTraits.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Dungeons/HedgeThornBell.h"
#include "../FPSGAMECharacter.h"
#include "../Skills/MagicOcclusion.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"

namespace BelltailDrum
{
	static TAutoConsoleVariable<int32> TraceStun(TEXT("fps.Belltail.TraceStun"),0,
		TEXT("Log authority hammer contact, counter, eligibility and the result of the normal stun roll."));

	// Find the first contact of a moving capsule with an expanding circle.
	// Radius at release covers the entire seed disc. For later slices do not
	// hit anyone already behind the trailing edge or retry a consumed dodge.
	static bool Crossing(const FVector& A,const FVector& B,double R,float Previous,float Radius,double& Alpha)
	{
		const double Start=FMath::Max(Previous,SeedRadius);
		const double Speed=Radius-Start;
		const FVector D=B-A;
		if (Previous>0.f && A.Size2D()+R<Previous) return false;
		const double Outer=Start+R;
		const double C=A.SizeSquared2D()-Outer*Outer;
		if (C<=0.) { Alpha=0.; return true; }
		// |A+tD|^2 - (Outer+t*Speed)^2. Test the interior minimum too,
		// so crossing the entire band during one hitch still counts.
		const double Q=D.SizeSquared2D()-Speed*Speed;
		const double L=A.X*D.X+A.Y*D.Y-Outer*Speed;
		const double T=Q>UE_SMALL_NUMBER ? FMath::Clamp(-L/Q,0.,1.) : 1.;
		if ((Q*T+2.*L)*T+C>0.) return false;
		const double Denominator=FMath::Sqrt(FMath::Max(0.,L*L-Q*C))-L;
		if (Denominator<=UE_SMALL_NUMBER) return false;
		Alpha=FMath::Clamp(C/Denominator,0.,1.);
		return true;
	}
}

void ABelltailSerpentLord::SampleDrumPlayers()
{
	DrumSamples.Reset();
	for (auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
	{
		const auto* PC=It->Get();
		APawn* Player=PC ? PC->GetPawn() : nullptr;
		if (!MonsterTargeting::IsLivingOpponent(Player)) continue;
		const APawn* Body=MonsterTargeting::ContactBody(Player);
		if (!IsValid(Body)) continue;
		const FVector Point=Body->GetActorLocation();
		if (Arena.IsValid && !Arena.IsInsideOrOn(Point)) continue;
		float R,HH;
		Body->GetSimpleCollisionCylinder(R,HH);
		FDrumSample& Sample=DrumSamples.AddDefaulted_GetRef();
		Sample.Player=Player;
		Sample.Body=Body;
		Sample.Point=Point;
		Sample.HalfHeight=HH;
	}
}

void ABelltailSerpentLord::ApplyGroundStun(APawn* Victim,float Seconds,float Damage,int32 Beat)
{
	if (!HasAuthority() || !IsValid(Victim) || Damage<=0.f || Seconds<=0.f) return;
	auto* Status=UCombatStatusFormula::GetOrAdd(Victim);
	if (!Status) return;
	const bool bActive=Status->IsStunned();
	// A single authority call owns immunity, equipment resistance and duration.
	// Do not re-roll on clients or force a second input lock after a resist.
	Status->AddStun(Seconds);
	if (!IsValid(Victim) || !IsValid(Status)) return;
	const bool bStunned=Status->IsStunned();
	if (bStunned && GetNetMode()!=NM_Standalone)
	{
		if (auto* Replica=Victim->FindComponentByClass<UFPSStatusReplicationComponent>())
			Replica->PublishWorldTargetEffects();
	}
	if (BelltailDrum::TraceStun.GetValueOnGameThread()!=0)
	{
		const bool bImmune=CombatControl::IsImmune(Victim) || MonsterTraits::IsStunImmune(Victim);
		const TCHAR* Result=bStunned ? (bActive ? TEXT("already_active") : TEXT("stunned")) :
			bImmune ? TEXT("immune") : Victim->IsPlayerControlled() ? TEXT("resisted") : TEXT("not_applied");
		UE_LOG(LogTemp,Display,TEXT("BelltailStun serial=%u move=%s beat=%d target=%s damage=%.1f base=%.2f result=%s"),
			uint32(Motion.Serial),*StaticEnum<EMove>()->GetNameStringByValue(int64(Motion.Move)),Beat,
			*GetNameSafe(Victim),Damage,Seconds,Result);
	}
}

void ABelltailSerpentLord::EndDrum()
{
	DrumSamples.Reset();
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
	if (Drum.Serial != Motion.Serial || !Drum.bHasBell || Index < DrumBeat || Index >= Count ||
		Frame < Contact(Index) - HalfWindow || Frame >= Contact(Index) + HalfWindow) return false;
	const uint16 Bit = uint16(1u << Index);
	if ((Drum.CounterMask | Drum.ReleasedMask) & Bit) return false;
	Drum.CounterMask |= Bit;
	UE_CLOG(TraceStun.GetValueOnGameThread()!=0,LogTemp,Display,TEXT("BelltailStun serial=%u beat=%d countered"),
		uint32(Motion.Serial),Index+1);
	Drum.LastCounterOffsetMs = int16(FMath::RoundToInt(FMath::Clamp((Frame-Contact(Index))*1000./60.,-250.,250.)));
	CounterPlayer = Striker;
	ForceNetUpdate();
	// An early third strike is armed until the hammer actually lands.
	if (Frame >= Contact(Index) && Streak(Drum.CounterMask, Index) == 3) BreakDrum();
	return true;
}

void ABelltailSerpentLord::BreakDrum()
{
	if (!HasAuthority() || Motion.Move != EMove::TailDrum || Drum.BrokenAt >= 0. || IsMonsterDead()) return;
	Drum.BrokenAt = Clock();
	APawn* Striker = CounterPlayer.Get();
	Enter(EMove::Idle);
	// Release the anchor and reduction before dispatching the synchronous stun.
	Combat->ReceiveStun(Striker, BelltailDrum::BreakSeconds, 0.f);
	if (IsMonsterDead()) return;
	// Keep the whole six-second weak point even when the combat component shortened a stun.
	ControlEnd = FMath::Max(ControlEnd, Drum.BrokenAt + BelltailDrum::BreakSeconds);
	if (Motion.Move != EMove::Stun_WeakpointOpen)
	{
		StopTravel();
		Enter(EMove::Stun_WeakpointOpen);
	}
}

void ABelltailSerpentLord::AdvanceDrum(double Age)
{
	using namespace BelltailDrum;
	const uint16 Serial = Motion.Serial;
	// The rendered wave uses fractional frames too. Keep the same cursor
	// for both endpoints so a skipped frame cannot leave a gap.
	const float Frame = float(FMath::Clamp(Age,0.,Duration)*60.);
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
			// A late bell strike before the boundary cancels this front. Never predict
			// it from a missing counter bit on a lagging client.
			const uint16 Bit = uint16(1u << DrumBeat);
			if (!(Drum.ReleasedMask & Bit))
			{
				Drum.ReleasedMask |= Bit;
				ForceNetUpdate();
				UE_CLOG(TraceStun.GetValueOnGameThread()!=0,LogTemp,Display,
					TEXT("BelltailStun serial=%u beat=%d released frame=%.2f"),uint32(Serial),DrumBeat+1,Frame);
			}
			const float Prior = LastFrame - HitFrame;
			const float From = Prior < HalfWindow ? 0.f : WaveRadius(Prior);
			const float To = WaveRadius(Phase);
			if (To > From) SweepDrum(From, To, Frame);
			if (Motion.Serial != Serial || IsMonsterDead() || IsActorBeingDestroyed()) return;
			if (Phase < HalfWindow + Travel) break;
			if (TraceStun.GetValueOnGameThread()!=0)
				for (const auto& Sample : DrumSamples)
					if (Sample.Player.IsValid() && !HitSet.Contains(Sample.Player))
						UE_LOG(LogTemp,Display,TEXT("BelltailStun serial=%u beat=%d target=%s no_crossing"),
							uint32(Serial),DrumBeat+1,*GetNameSafe(Sample.Player.Get()));
		}
		HitSet.Reset();
		++DrumBeat;
	}
	LastFrame = Frame;
	if (Age<Duration) SampleDrumPlayers();
	if (Age >= Duration)
	{
		NextAttack = Clock() + .24;
		Enter(EMove::Idle);
	}
}

void ABelltailSerpentLord::SweepDrum(float Previous, float Radius, float Frame)
{
	using namespace BelltailDrum;
	const uint16 Serial = Motion.Serial;
	const FVector Center = Drum.Origin;
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), Center, Radius + 90.f, Opponents);
	// Include previously nearby players even if their current position has
	// already left this tick's broad phase. No motion history for respawns.
	for (const auto& Sample : DrumSamples)
		if (Sample.Player.IsValid() && FVector::DistSquared2D(Sample.Point,Center)<=FMath::Square(double(Radius)+180.))
			Opponents.AddUnique(Sample.Player.Get());
	const float Release=float(Contact(DrumBeat)+HalfWindow);
	const float Span=Frame-LastFrame;
	const float StartT=FMath::Clamp((Release-LastFrame)/Span,0.f,1.f);
	const float EndT=FMath::Clamp((Release+Travel-LastFrame)/Span,0.f,1.f);
	const bool bTrace=TraceStun.GetValueOnGameThread()!=0;
	// Most of the expanding annulus crosses no new pawn. Only walk attached
	// gear on frames where an eligible target actually needs a cover trace.
	TOptional<FCollisionQueryParams> Sight;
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
		const auto* Prior=DrumSamples.FindByPredicate([&](const FDrumSample& S)
		{
			return S.Player.Get()==Victim && S.Body.Get()==Body;
		});
		FVector From=Point;
		float OldHH=HH;
		// Do not synthesize a path through the arena for a teleport or
		// a stale pawn. Start/end are clipped to this beat, even on a hitch.
		if (Prior && LastFrame>=0.f && Span<=30.f &&
			FVector::DistSquared(Prior->Point,Point)<=FMath::Square(50.+Span*30.))
		{
			From=Prior->Point;
			OldHH=Prior->HalfHeight;
		}
		const FVector A=FMath::Lerp(From,Point,double(StartT))-Center;
		const FVector B=FMath::Lerp(From,Point,double(EndT))-Center;
		double Alpha=0.;
		if (!Crossing(A,B,R,Previous,Radius,Alpha)) continue;
		const double T=FMath::Lerp(double(StartT),double(EndT),Alpha);
		const double Feet=FMath::Lerp(From.Z-OldHH,Point.Z-HH,T);
		// Commit the crossing before dispatch. A successful dodge, clean jump
		// or cover consumes this beat, including the visual wake behind it.
		HitSet.Add(Victim);
		if (!Victim->CanBeDamaged() || FMath::Abs(Feet-Center.Z)>48.)
		{
			UE_CLOG(bTrace,LogTemp,Display,TEXT("BelltailStun serial=%u beat=%d target=%s height_or_protected dz=%.1f"),
				uint32(Serial),DrumBeat+1,*GetNameSafe(Victim),Feet-Center.Z);
			continue;
		}
		const auto* HP = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const auto* Player = Cast<AFPSGAMECharacter>(Victim);
		if ((HP && HP->IsInvulnerable()) || (Player && Player->IsDodging()))
		{
			UE_CLOG(bTrace,LogTemp,Display,TEXT("BelltailStun serial=%u beat=%d target=%s invulnerable_or_dodge"),
				uint32(Serial),DrumBeat+1,*GetNameSafe(Victim));
			continue;
		}
		if (!Sight.IsSet())
		{
			auto& Query=Sight.Emplace(SCENE_QUERY_STAT(BelltailDrumSight),true,this);
			for (APawn* Pawn : Opponents)
			{
				if (!IsValid(Pawn)) continue;
				Query.AddIgnoredActor(Pawn);
				Query.AddIgnoredActor(MonsterTargeting::ContactBody(Pawn));
				Pawn->ForEachAttachedActors([&Query](AActor* A) { Query.AddIgnoredActor(A); return true; });
			}
		}
		if (!MagicOcclusion::HasExposure(GetWorld(), Body, Center + FVector(0,0,38), Sight.GetValue(), this))
		{
			UE_CLOG(bTrace,LogTemp,Display,TEXT("BelltailStun serial=%u beat=%d target=%s cover"),
				uint32(Serial),DrumBeat+1,*GetNameSafe(Victim));
			continue;
		}
		const float Raw = FMath::Max(0.f, MagicAttack * DrumDamageMultiplier);
		const float HealthBefore=HP ? HP->Health : 0.f;
		const float Applied = UGameplayStatics::ApplyDamage(Victim, Raw, GetController(), this, UStatusMagicDamage::StaticClass());
		if (Motion.Serial != Serial || IsMonsterDead() || IsActorBeingDestroyed()) return;
		if (Applied > 0.f && MonsterTargeting::IsLivingOpponent(Victim))
		{
			if (!Player && IsValid(HP) && HP->Health>=HealthBefore) continue;
			ApplyGroundStun(Victim,1.f,Applied,DrumBeat+1);
		}
		else UE_CLOG(bTrace,LogTemp,Display,TEXT("BelltailStun serial=%u beat=%d target=%s damage_rejected_or_dead"),
			uint32(Serial),DrumBeat+1,*GetNameSafe(Victim));
	}
}
