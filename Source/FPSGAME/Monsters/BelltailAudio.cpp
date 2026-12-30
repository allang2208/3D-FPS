#include "BelltailSerpentLord.h"
#include "BelltailDrum.h"
#include "M14SoftBodyDeath.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace BelltailAudio
{
enum class ECue : uint8
{
	Awake, Idle, Rattle, Start, Crawl, Rush, Brake, Bite, FangHit, Sweep, SweepDrop, TailHit, Lunge,
	RearDrop, Slam, SlamDrop, Shriek, ShriekHit, Lift,
	Beat1, Beat2, Beat3, Wave, Counter1, Counter2, Break, Expose, Expose6, Hurt1, Hurt2,
	Push, StunIn, Stun, Recover, Death, Fall, TailFall, Count
};

static const TArray<FSoftObjectPath>& Paths()
{
	static const TArray<FSoftObjectPath> All = []()
	{
		const TCHAR* Names[] = {
			TEXT("Awake"), TEXT("Idle"), TEXT("Rattle"), TEXT("Start"), TEXT("Crawl"), TEXT("Rush"),
			TEXT("Brake"), TEXT("Bite"), TEXT("FangHit"), TEXT("Sweep"), TEXT("SweepDrop"), TEXT("TailHit"),
			TEXT("Lunge"), TEXT("RearDrop"), TEXT("Slam"), TEXT("SlamDrop"), TEXT("Shriek"), TEXT("ShriekHit"),
			TEXT("Lift"),
			TEXT("Beat1"), TEXT("Beat2"), TEXT("Beat3"), TEXT("Wave"), TEXT("Counter1"), TEXT("Counter2"),
			TEXT("Break"), TEXT("Expose"), TEXT("Expose6"), TEXT("Hurt1"), TEXT("Hurt2"), TEXT("Push"),
			TEXT("StunIn"), TEXT("Stun"), TEXT("Recover"), TEXT("Death"), TEXT("Fall"), TEXT("TailFall")
		};
		static_assert(UE_ARRAY_COUNT(Names) == int32(ECue::Count));
		TArray<FSoftObjectPath> Out;
		for (const TCHAR* Key : Names)
			Out.Emplace(FString::Printf(TEXT("/Game/Monsters/BelltailSerpent/Audio/R2/SW_BT_%s.SW_BT_%s"), Key, Key));
		// Printed at the slower 48 source frames/s. Play at unity pitch on the action clock.
		Out[int32(ECue::Shriek)] = FSoftObjectPath(TEXT("/Game/Monsters/BelltailSerpent/Shriek/RoarR1/SW_BT_ResonantRoar.SW_BT_ResonantRoar"));
		return Out;
	}();
	return All;
}

static ECue Track(EBelltailMove Move, bool bBroken)
{
	using M = EBelltailMove;
	switch (Move)
	{
	case M::Awaken: return ECue::Awake;
	case M::Idle: return ECue::Idle;
	case M::IdleToSlither: return ECue::Start;
	case M::SlitherToIdle: return ECue::Brake;
	case M::FangBite: return ECue::Bite;
	case M::TailHammerSweep: return ECue::Sweep;
	case M::CoilLunge: return ECue::Lunge;
	case M::TailGroundSlam: return ECue::Slam;
	case M::SonicShriek: return ECue::Shriek;
	case M::TailDrum: return ECue::Lift;
	case M::Pushback: return ECue::Push;
	case M::IdleToStun: return ECue::StunIn;
	case M::Stun: return ECue::Stun;
	case M::StunToIdle: return ECue::Recover;
	case M::Stun_WeakpointOpen: return bBroken ? ECue::Expose6 : ECue::Expose;
	default: return ECue::Count;
	}
}

static UAudioComponent* MakeVoice(ABelltailSerpentLord& Actor, FName Bone, float Radius, float Falloff)
{
	auto* V = NewObject<UAudioComponent>(&Actor);
	V->bAutoActivate = false;
	V->bAutoDestroy = false;
	V->bStopWhenOwnerDestroyed = true;
	V->SetupAttachment(Actor.GetMesh(), Bone);
	V->bOverrideAttenuation = true;
	V->bAllowSpatialization = true;
	V->AttenuationOverrides.bSpatialize = true;
	V->AttenuationOverrides.bAttenuate = true;
	V->AttenuationOverrides.AttenuationShapeExtents = FVector(Radius,0,0);
	V->AttenuationOverrides.FalloffDistance = Falloff;
	V->RegisterComponent();
	return V;
}

// A crawl/rush loop represents exactly 416 cm, not one second or one animation repeat.
// Correct small proxy phase errors through the playback speed; seek only on entry or a large correction.
struct FGlide
{
	TWeakObjectPtr<UAudioComponent> Voice;
	float Phase = 0.f;
	float Pitch = 0.f;
	float Gain = 0.f;
	bool bRunning = false;

	void Silence()
	{
		if (!bRunning) return;
		if (auto* V = Voice.Get()) V->FadeOut(.055f, 0.f);
		bRunning = false;
	}

	void Follow(USoundBase* Sound, float Seconds, float Cycle, float Hz, float Weight, float Dt)
	{
		auto* V = Voice.Get();
		if (!V || !Sound || Weight < .025f)
		{
			Silence();
			return;
		}
		if (bRunning) Phase = FMath::Frac(Phase + Pitch * Dt / Seconds);
		const float Error = Cycle - Phase - FMath::RoundToFloat(Cycle - Phase);
		if (!bRunning || !V->IsPlaying() || FMath::Abs(Error) > .145f)
		{
			V->Stop();
			Phase = Cycle;
			Pitch = FMath::Clamp(Seconds*Hz, .28f, 1.65f);
			Gain = Weight;
			V->SetSound(Sound);
			V->SetPitchMultiplier(Pitch);
			V->SetVolumeMultiplier(Gain);
			V->FadeIn(.032f,1.f,Cycle*Seconds);
			bRunning = true;
			return;
		}
		const float TargetRate = FMath::Clamp(Seconds*(Hz + 2.7f*Error),.28f,1.65f);
		if (FMath::Abs(Pitch - TargetRate) > .006f)
		{
			Pitch = TargetRate;
			V->SetPitchMultiplier(Pitch);
		}
		if (FMath::Abs(Gain - Weight) > .008f)
		{
			Gain = Weight;
			V->SetVolumeMultiplier(Gain);
		}
	}
};
}

struct FBelltailAudio
{
	using ECue = BelltailAudio::ECue;
	TWeakObjectPtr<UAudioComponent> Head, Tail;
	BelltailAudio::FGlide Slow, Fast;
	ECue Playing = ECue::Count;
	uint16 Serial = 0, Rhythm = 0, Beats = 0, Responses = 0, Waves = 0;
	uint8 PlayedContacts = 0;
	int32 LiftIndex = INDEX_NONE;
	int32 BreathSegment = INDEX_NONE;
	int32 LastRattle = INDEX_NONE;
	double LastUpdate = -1., NextDistance = 0., StartTime = -1., PreviousShriek = -1.;
	float Speed = 0.f;
	bool bNear = false, bStarted = false, bDying = false, bFall = false, bTailFall = false;

	void Leave(bool bStartingGlide = false)
	{
		if (auto* V = Head.Get())
		{
			if (bStartingGlide && Playing==ECue::Start && V->IsPlaying()) V->FadeOut(.07f,0.f);
			else V->Stop();
		}
		if (auto* V = Tail.Get()) V->Stop();
		Slow.Silence();
		Fast.Silence();
		bStarted = false;
		Playing = ECue::Count;
		LiftIndex = LastRattle = BreathSegment = INDEX_NONE;
	}

	void Glide(float Cycle, float Velocity, float Dt, float Alpha, USoundBase* Crawl, USoundBase* Rush)
	{
		if (Velocity < 12.f || !bNear)
		{
			Speed = 0.f;
			Slow.Silence();
			Fast.Silence();
			return;
		}
		Speed = Speed < 1.f ? Velocity : FMath::FInterpTo(Speed, Velocity, Dt, 12.f);
		const float Level = FMath::SmoothStep(12.f,135.f,Speed);
		const float Hz = Speed / 416.f;
		Slow.Follow(Crawl, 416.f/205.f, Cycle, Hz, Level*FMath::Sqrt(1.f-Alpha), Dt);
		Fast.Follow(Rush, 416.f/420.f, Cycle, Hz, Level*FMath::Sqrt(Alpha), Dt);
	}
};

void ABelltailSerpentLord::GatherSerpentSounds(TArray<FSoftObjectPath>& Out)
{
	for (const auto& P : BelltailAudio::Paths()) Out.AddUnique(P);
}

void ABelltailSerpentLord::PrepareSerpentAudio()
{
	if (SerpentAudio || !GetWorld() || !GetWorld()->IsGameWorld() || GetWorld()->bIsTearingDown ||
		GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || IsMonsterDead() ||
		(GetGameInstance() && GetGameInstance()->IsDedicatedServerInstance())) return;
	// Reuse the same asynchronous encounter ticket as the mesh, and pin all waves before its release.
	SerpentSounds.Reserve(int32(BelltailAudio::ECue::Count));
	for (const auto& P : BelltailAudio::Paths())
		SerpentSounds.Add(Cast<USoundBase>(P.ResolveObject()));
	SerpentAttenuation = NewObject<USoundAttenuation>(this);
	auto& Att = SerpentAttenuation->Attenuation;
	Att.bSpatialize = Att.bAttenuate = true;
	Att.AttenuationShapeExtents = FVector(255.f,0,0);
	Att.FalloffDistance = 3150.f;
	SerpentAudio = MakeShared<FBelltailAudio>();
	auto& S = *SerpentAudio;
	S.Head = BelltailAudio::MakeVoice(*this,TEXT("throat_core"),245.f,3100.f);
	S.Tail = BelltailAudio::MakeVoice(*this,TEXT("tail_hammer"),230.f,2900.f);
	S.Slow.Voice = BelltailAudio::MakeVoice(*this,TEXT("abdomen_05"),200.f,1740.f);
	S.Fast.Voice = BelltailAudio::MakeVoice(*this,TEXT("abdomen_05"),240.f,2310.f);
}

void ABelltailSerpentLord::StopSerpentAudio()
{
	if (!SerpentAudio) return;
	SerpentAudio->Leave();
	if (auto* V = SerpentAudio->Slow.Voice.Get()) V->Stop();
	if (auto* V = SerpentAudio->Fast.Voice.Get()) V->Stop();
	if (SerpentAudio->bDying)
	{
		if (auto* Solver = FindComponentByClass<UM14SoftBodyDeathComponent>())
		{
			Solver->OnGroundImpact.RemoveAll(this);
			Solver->OnAttachmentImpact.RemoveAll(this);
		}
	}
	SerpentAudio.Reset();
	SerpentSounds.Reset();
	SerpentAttenuation = nullptr;
}

void ABelltailSerpentLord::PlaySerpentAt(uint8 Id, const FVector& At, float Gain, float Offset)
{
	if (!SerpentAudio || !SerpentSounds.IsValidIndex(Id) || !SerpentAttenuation ||
		!UGameplayStatics::AreAnyListenersWithinRange(this, At, 3450.f)) return;
	USoundBase* Sound = SerpentSounds[Id].Get();
	if (!Sound || Offset >= Sound->Duration) return;
	UGameplayStatics::PlaySoundAtLocation(this, Sound, At, Gain, 1.f, FMath::Max(0.f,Offset), SerpentAttenuation);
}

void ABelltailSerpentLord::PresentSerpentAudio(float Age, float Time)
{
	using ECue = BelltailAudio::ECue;
	auto& S = *SerpentAudio;
	if (Motion.Move == EMove::Death)
	{
		// The V5 collapse owns both contacts before the handoff. Mark skipped
		// transients consumed too, so the settling solver cannot replay them.
		if (!S.bDying) return;
		auto Impact=[&](bool& bPlayed,int32 Frame,ECue Cue,const FVector& Site,float Gain)
		{
			const float Since=Age-Frame/60.f;
			if (bPlayed || Since<0.f) return;
			bPlayed=true;
			if (Since<.21f)
				PlaySerpentAt(uint8(Cue),GetMesh()->GetComponentTransform().TransformPosition(Site),Gain,Since);
		};
		// Mesh-space sites from reactions.py / death_contacts.json.
		Impact(S.bFall,70,ECue::Fall,FVector(129.291,127.627,44.821),.88f);
		Impact(S.bTailFall,114,ECue::TailFall,FVector(17.609,-476.541,38.386),.82f);
		return;
	}
	const double LocalTime = GetWorld()->GetTimeSeconds();
	const bool bNew = S.Serial != Motion.Serial || S.StartTime != Motion.Start;
	const float Dt = S.LastUpdate < 0. ? 0.f : float(FMath::Max(0., LocalTime-S.LastUpdate));
	S.LastUpdate = LocalTime;
	if (bNew)
	{
		S.Leave(Motion.Move==EMove::Slither);
		S.Serial = Motion.Serial;
		S.StartTime = Motion.Start;
		S.PlayedContacts = 0;
		S.Speed = 0.f;
		if (Motion.Move==EMove::HitReact && Motion.HurtVoice!=0 && Age<.25f)
			PlaySerpentAt(uint8(Motion.HurtVoice==1 ? ECue::Hurt1 : ECue::Hurt2),GetActorLocation(),.72f,Age);
	}
	// Play host and proxy contacts through the same monotonically sampled pose.
	// A late packet seeks into the physical hit only, never replays the swing.
	for (const FBelltailStrikeSound& Hit : Motion.Contacts)
	{
		if (Hit.Serial != Motion.Serial || Hit.Part >= 3) continue;
		const uint8 Bit = uint8(1u << Hit.Part);
		if (S.PlayedContacts & Bit) continue;
		const float Since = Age - Belltail::Duration(Motion.Move,Hit.Frame);
		if (Since < 0.f) continue;
		S.PlayedContacts |= Bit;
		if (Since < .30f) PlaySerpentAt(Hit.Cue,Hit.At,.93f,Since);
	}
	if (bNew || LocalTime >= S.NextDistance)
	{
		S.bNear = UGameplayStatics::AreAnyListenersWithinRange(this,GetActorLocation(),4100.f);
		S.NextDistance = LocalTime + .2;
	}
	if (Motion.Move == EMove::Slither)
	{
		const auto* Move = GetCharacterMovement();
		const float Velocity = Move && Move->IsMovingOnGround() ? float(GetVelocity().Size2D()) : 0.f;
		S.Glide(Wave, Velocity, Dt, GaitMix, SerpentSounds[int32(ECue::Crawl)], SerpentSounds[int32(ECue::Rush)]);
		return;
	}
	const bool bBroken = Motion.Move == EMove::Stun_WeakpointOpen && Motion.bBellBreak;
	if (Motion.Move == EMove::TailDrum || (bBroken && Drum.BrokenAt>=0. && FMath::Abs(Motion.Start-Drum.BrokenAt)<.01))
		PresentHammerAudio(Motion.Start+double(Age));
	if (!S.bNear)
	{
		if (S.bStarted) S.Leave();
		return;
	}
	const ECue Id = BelltailAudio::Track(Motion.Move, bBroken);
	if (Id == ECue::Count) return;

	// R2 masters already encode the 1.22x sweep, faster recoveries and the six-second
	// break hold. Do not pitch them a second time. Only true loops use the clip phase.
	float Cursor = Age;
	// An extended stun can outlast either master. Loop only the open-throat
	// breaths, reserving the printed last 37 frames for the actual recovery.
	if (Id==ECue::Expose || Id==ECue::Expose6)
	{
		const int32 Native = Id==ECue::Expose6 ? 360 : 216;
		const int32 Extra = FMath::Max(0,int32(Motion.ExposureFrames)-Native);
		if (Extra>0)
		{
			const float Frame=Age*60.f;
			const float Period=float(Native-37-27);
			const bool bRecovery=Frame>=Native+Extra-37;
			const int32 Part=bRecovery ? MAX_int32 : FMath::FloorToInt(FMath::Max(0.f,Frame-27.f)/Period);
			Cursor=Age-(bRecovery ? float(Extra) : Part*Period)/60.f;
			if (S.BreathSegment!=Part)
			{
				if (Part!=0) S.bStarted=false;
				S.BreathSegment=Part;
			}
		}
	}
	// V5.1 removes only the front of each printed wind-up. Keep the
	// metal, snap and both follow-up bites at unity pitch and on their keys.
	float Lead = 0.f;
	switch (Id)
	{
	case ECue::Bite: Lead = 6.f/60.f; break;
	case ECue::Lunge: Lead = 7.f/60.f; break;
	case ECue::Sweep: Lead = 3.f/(60.f*Belltail::SweepRate); break;
	case ECue::Slam: Lead = 10.f/60.f; break;
	default: break;
	}
	Cursor += Lead;
	// V5 lead-in lasts twenty frames. Place the selected print's 412 ms
	// plate catch on F11, with its decay crossing into the distance loop.
	if (Id==ECue::Start) Cursor+=.229f;
	bool bLoop = false;
	if (Id == ECue::Idle || Id == ECue::Stun)
	{
		bLoop = true;
		Cursor = Time;
	}
	if (Id == ECue::Idle)
	{
		const int32 Lap = FMath::FloorToInt(Age/5.6f);
		const float Since = Time - 4.28f;
		if (Since >= 0.f && Since < .12f && S.LastRattle != Lap)
		{
			S.LastRattle = Lap;
			PlaySerpentAt(uint8(ECue::Rattle),GetMesh()->GetSocketLocation(TEXT("tail_hammer")),.56f,Since);
		}
	}
	if (Id == ECue::Lift)
	{
		constexpr float Period = BelltailDrum::Interval/60.f;
		const int32 Index = FMath::FloorToInt(Age/Period);
		if (Index >= BelltailDrum::Count) return;
		Cursor = Age - Index*Period;
		if (Index != S.LiftIndex)
		{
			S.LiftIndex = Index;
			S.bStarted = false;
		}
	}
	const bool bRear = Id == ECue::Sweep || Id == ECue::Lift;
	auto* V = bRear ? S.Tail.Get() : S.Head.Get();
	auto* Sound = SerpentSounds[int32(Id)].Get();
	if (!Sound || !V || (!bLoop && Cursor >= Sound->Duration)) return;
	if (S.bStarted && S.Playing == Id && (!bLoop || V->IsPlaying())) return;
	V->Stop();
	V->SetSound(Sound);
	V->SetPitchMultiplier(1.f);
	V->SetVolumeMultiplier(Id == ECue::Lift ? .79f : 1.f);
	if (bLoop) V->FadeIn(.045f,1.f,Cursor);
	else if (Lead>0.f && Age<.04f) V->FadeIn(.009f,1.f,Cursor);
	else V->Play(Cursor);
	S.bStarted = true;
	S.Playing = Id;
}

void ABelltailSerpentLord::PresentHammerAudio(double Now)
{
	using namespace BelltailDrum;
	using ECue = BelltailAudio::ECue;
	auto& S = *SerpentAudio;
	const bool bBroken = Motion.Move != EMove::TailDrum;
	if (bBroken ? !Drum.CounterMask : Drum.Serial != Motion.Serial) return;
	if (S.Rhythm != Drum.Serial)
	{
		S.Rhythm = Drum.Serial;
		S.Beats = S.Responses = S.Waves = 0;
	}
	const double Frame = (Now-Motion.Start)*60.;
	const int32 Index = bBroken ? int32(FMath::FloorLog2(uint32(Drum.CounterMask)))
		: FMath::FloorToInt((Frame-First)/Interval);
	if (Index < 0 || Index >= Count) return;
	const int32 Chain = Streak(Drum.CounterMask, Index);
	if (bBroken && Chain < 3) return;
	// Early counters sound on contact. For a late counter, align the response
	// with the server's bell hit, not with packet delivery or an earlier thump.
	const float Delay = Chain ? FMath::Max(0.f,Drum.LastCounterOffsetMs*.001f) : 0.f;
	const float Age = bBroken ? float(Now-Drum.BrokenAt) + Delay : float((Frame-Contact(Index))/60.);
	if (Age < 0.f || Age > .82f) return;
	const uint16 Bit = uint16(1u << Index);
	if (!(S.Beats & Bit) && Age < .16f)
	{
		S.Beats |= Bit;
		PlaySerpentAt(uint8(ECue::Beat1) + Index%3,Drum.Origin,Chain ? .49f : .9f,Age);
	}
	// A counter can arrive on either side of contact. Its response must not
	// consume the impact bit, and only the replicated break can start Break.
	if (Chain)
	{
		if (Chain == 3 && !bBroken) return;
		const float SinceCounter = Age-Delay;
		if (!(S.Responses & Bit) && SinceCounter >= 0.f && SinceCounter < .3f)
		{
			S.Responses |= Bit;
			const ECue Id = bBroken ? ECue::Break : (Chain == 1 ? ECue::Counter1 : ECue::Counter2);
			PlaySerpentAt(uint8(Id),Drum.Origin,bBroken ? 1.f : .82f,SinceCounter);
		}
		return;
	}
	const float SinceRelease = Age-HalfWindow/60.f;
	if ((Drum.ReleasedMask & Bit) && !(S.Waves & Bit) && SinceRelease >= 0.f && SinceRelease < .54f)
	{
		S.Waves |= Bit;
		PlaySerpentAt(uint8(ECue::Wave), Drum.Origin, .69f, SinceRelease);
	}
}

void ABelltailSerpentLord::EmitPartImpact(int32 Part, int32 Frame, bool bDrop, const FVector& At)
{
	using ECue = BelltailAudio::ECue;
	if (!HasAuthority() || Part < 0 || Part >= 8 || (SoundedContacts & (1u << Part))) return;
	ECue Id = Motion.Move == EMove::TailHammerSweep ? ECue::TailHit : ECue::FangHit;
	if (bDrop)
	{
		switch (Motion.Move)
		{
		case EMove::TailHammerSweep: Id = ECue::SweepDrop; break;
		case EMove::CoilLunge: Id = ECue::RearDrop; break;
		case EMove::TailGroundSlam: Id = ECue::SlamDrop; break;
		default: return;
		}
	}
	SoundedContacts |= uint8(1u << Part);
	if (Belltail::IsHeavyStrike(Motion.Move) || Motion.Move==EMove::FangBite)
	{
		// At most three entries, retained until Enter resets the action. All
		// contact samples precede recovery acceleration, even in the double bite.
		FBelltailStrikeSound& Hit = Motion.Contacts.AddDefaulted_GetRef();
		Hit.Serial = Motion.Serial;
		Hit.Frame = uint8(Frame);
		Hit.Part = uint8(Part);
		Hit.Cue = uint8(Id);
		Hit.At = FVector_NetQuantize(At);
		ForceNetUpdate();
		return;
	}
	MulticastSerpentAudio(uint8(Id), At, Clock());
}

void ABelltailSerpentLord::EmitHurt()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	const double Now = Clock();
	if (NextHurtVoice > Now) return;
	NextHurtVoice = Now + .23;
	using ECue = BelltailAudio::ECue;
	MulticastSerpentAudio(uint8((HurtAlternator++ & 1) ? ECue::Hurt2 : ECue::Hurt1),GetActorLocation(),Now);
}

void ABelltailSerpentLord::MulticastSerpentAudio_Implementation(uint8 Id, FVector_NetQuantize At, double ServerTime)
{
	if (!SerpentAudio || IsMonsterDead()) return;
	const float Age = FMath::Max(0.f,float(Clock() - ServerTime));
	if (Age > .30f) return;
	using ECue = BelltailAudio::ECue;
	const bool bHurt = Id == uint8(ECue::Hurt1) || Id == uint8(ECue::Hurt2);
	PlaySerpentAt(Id,At,bHurt ? .72f : .93f,Age);
}

void ABelltailSerpentLord::PlayShriekContact(double ServerTime)
{
	if (!SerpentAudio || IsMonsterDead() || ServerTime <= SerpentAudio->PreviousShriek) return;
	SerpentAudio->PreviousShriek = ServerTime;
	const float Age = FMath::Max(0.f,float(Clock() - ServerTime));
	USoundBase* Sound = SerpentSounds[int32(BelltailAudio::ECue::ShriekHit)].Get();
	if (Sound && Age < .30f && Age < Sound->Duration)
		UGameplayStatics::PlaySound2D(this,Sound,.56f,1.f,Age);
}

void ABelltailSerpentLord::BeginDeathAudio()
{
	if (!SerpentAudio || SerpentAudio->bDying) return;
	SerpentAudio->Leave();
	SerpentAudio->bDying = true;
	const float Age = FMath::Max(0.f,float(Clock()-Motion.Start));
	PlaySerpentAt(uint8(BelltailAudio::ECue::Death),GetActorLocation(),1.f,Age);
}

void ABelltailSerpentLord::ListenForCorpseImpacts()
{
	if (!SerpentAudio || !SerpentAudio->bDying) return;
	// The normal V5 handoff is after both authored contacts. Avoid enabling
	// per-node impact reporting when neither callback can emit another sound.
	if (SerpentAudio->bFall && SerpentAudio->bTailFall) return;
	auto* Solver = FindComponentByClass<UM14SoftBodyDeathComponent>();
	if (!Solver || !Solver->IsActive()) return;
	Solver->SeparateImpactBones(TEXT("tail_hammer"),TEXT("tail_hammer_tip"));
	Solver->OnGroundImpact.AddUObject(this,&ABelltailSerpentLord::OnBodyImpact);
	Solver->OnAttachmentImpact.AddUObject(this,&ABelltailSerpentLord::OnHammerImpact);
}

void ABelltailSerpentLord::OnBodyImpact(const FVector& Location, float Speed)
{
	if (!SerpentAudio || !SerpentAudio->bDying || SerpentAudio->bFall) return;
	SerpentAudio->bFall = true;
	PlaySerpentAt(uint8(BelltailAudio::ECue::Fall),Location,.88f*FMath::Clamp(Speed/270.f,.4f,1.12f));
}

void ABelltailSerpentLord::OnHammerImpact(const FVector& Location, float Speed)
{
	if (!SerpentAudio || !SerpentAudio->bDying || SerpentAudio->bTailFall) return;
	SerpentAudio->bTailFall = true;
	PlaySerpentAt(uint8(BelltailAudio::ECue::TailFall),Location,.82f*FMath::Clamp(Speed/270.f,.4f,1.12f));
}
