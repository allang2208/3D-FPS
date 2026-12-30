#include "CrimsonAntlerMoth.h"
#include "CrimsonAntlerMothAnimInstance.h"
#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace CrimsonMothAudio
{
using EState = ECrimsonAntlerMothState;
enum class ECue : uint8
{
	Hover, Chase, Alert, Ram, Sweep, Dive, Gust, Lullaby, WindFront, AmberWave, Pollen,
	HornHit, ClawHit, Hurt1, Hurt2, Stun, Knockdown, Downed, Recover, Death, Count
};

static const TArray<FSoftObjectPath>& Paths()
{
	static const TArray<FSoftObjectPath> Result = []()
	{
		const TCHAR* Keys[] = {
			TEXT("Hover"), TEXT("Chase"), TEXT("Alert"), TEXT("Ram"), TEXT("Sweep"),
			TEXT("Dive"), TEXT("Gust"), TEXT("Lullaby"), TEXT("WindFront"), TEXT("AmberWave"),
			TEXT("Pollen"), TEXT("HornHit"), TEXT("ClawHit"), TEXT("Hurt1"), TEXT("Hurt2"),
			TEXT("Stun"), TEXT("Knockdown"), TEXT("Downed"), TEXT("Recover"), TEXT("Death")
		};
		static_assert(UE_ARRAY_COUNT(Keys) == int32(ECue::Count));
		TArray<FSoftObjectPath> Out;
		for (const TCHAR* Key : Keys)
		{
			Out.Emplace(FString::Printf(TEXT("/Game/Monsters/CrimsonAntlerMoth/Audio/R1/SW_CAM_%s.SW_CAM_%s"), Key, Key));
		}
		return Out;
	}();
	return Result;
}

// A single async handle pins the shared 20 assets for the two T8 moths.
// Encounter preload uses exactly this list. F6 and direct spawns can start cold.
struct FBank
{
	TSharedPtr<FStreamableHandle> Pin;
	TStrongObjectPtr<USoundAttenuation> TransientField;
	TWeakObjectPtr<USoundBase> Waves[int32(ECue::Count)];

	FBank()
	{
		Pin = UAssetManager::GetStreamableManager().RequestAsyncLoad(
			Paths(), FStreamableDelegate(), FStreamableManager::AsyncLoadHighPriority);
		TransientField.Reset(NewObject<USoundAttenuation>(GetTransientPackage()));
		auto& A = TransientField->Attenuation;
		A.bSpatialize = true;
		A.bAttenuate = true;
		A.AttenuationShapeExtents = FVector(310.f, 0.f, 0.f);
		A.FalloffDistance = 3050.f;
	}

	USoundBase* Get(ECue Id)
	{
		const int32 Index = int32(Id);
		if (USoundBase* Cached = Waves[Index].Get()) return Cached;
		auto* Loaded = Cast<USoundBase>(Paths()[Index].ResolveObject());
		Waves[Index] = Loaded;
		return Loaded;
	}

	static TSharedPtr<FBank> Acquire()
	{
		static TWeakPtr<FBank> Shared;
		if (auto Existing = Shared.Pin()) return Existing;
		auto Result = MakeShared<FBank>();
		Shared = Result;
		return Result;
	}
};

static UAudioComponent* MakeVoice(AActor& Owner, float Inner, float Falloff, bool bWorld = false)
{
	auto* V = NewObject<UAudioComponent>(&Owner);
	V->bAutoActivate = false;
	V->bAutoDestroy = false;
	V->bStopWhenOwnerDestroyed = true;
	V->SetupAttachment(Owner.GetRootComponent());
	if (bWorld) V->SetAbsolute(true, true, true);
	V->bAllowSpatialization = true;
	V->bOverrideAttenuation = true;
	V->AttenuationOverrides.bAttenuate = true;
	V->AttenuationOverrides.bSpatialize = true;
	V->AttenuationOverrides.AttenuationShapeExtents = FVector(Inner, 0.f, 0.f);
	V->AttenuationOverrides.FalloffDistance = Falloff;
	V->RegisterComponent();
	return V;
}

static ECue ActionCue(EState State)
{
	switch (State)
	{
	case EState::AttackAntlerRam: return ECue::Ram;
	case EState::AttackMeleeSweep: return ECue::Sweep;
	case EState::AttackDive: return ECue::Dive;
	case EState::AttackWingGust: return ECue::Gust;
	case EState::SkillLullaby: return ECue::Lullaby;
	case EState::Stun: return ECue::Stun;
	case EState::Knockdown: return ECue::Knockdown;
	case EState::DownedLoop: return ECue::Downed;
	case EState::KnockdownRecover: return ECue::Recover;
	case EState::Dead: return ECue::Death;
	default: return ECue::Count;
	}
}

// Hover and chase each contain four complete strokes. Both channels advance
// at the evaluator's cycle rate, not the raw movement speed or clip rate.
struct FWing
{
	TWeakObjectPtr<UAudioComponent> Voice;
	float ExpectedPhase = 0.f;
	float Pitch = 0.f;
	float Gain = 0.f;
	bool bPlaying = false;

	void Silence()
	{
		if (bPlaying)
		{
			if (auto* V = Voice.Get()) V->FadeOut(.045f, 0.f);
			bPlaying = false;
		}
	}

	void Update(FBank& Bank, ECue Id, float Seconds, float Phase, float Hz, float Weight, bool bAlign)
	{
		if (Weight < .025f)
		{
			Silence();
			return;
		}
		UAudioComponent* V = Voice.Get();
		if (!V) return;
		const float NewPitch = Hz * Seconds;
		const float Error = FMath::Abs(FMath::UnwindDegrees((ExpectedPhase - Phase) * 360.f)) / 360.f;
		if (!bPlaying || !V->IsPlaying() || (bAlign && Error > .055f))
		{
			auto* Sound = Bank.Get(Id);
			if (!Sound) return;
			V->Stop();
			V->SetSound(Sound);
			V->SetPitchMultiplier(NewPitch);
			V->SetVolumeMultiplier(Weight);
			V->FadeIn(.022f, 1.f, Phase * Seconds);
			bPlaying = true;
			ExpectedPhase = Phase;
			Pitch = NewPitch;
			Gain = Weight;
			return;
		}
		if (FMath::Abs(Pitch - NewPitch) > .002f)
		{
			V->SetPitchMultiplier(NewPitch);
			Pitch = NewPitch;
		}
		if (FMath::Abs(Gain - Weight) > .005f)
		{
			V->SetVolumeMultiplier(Weight);
			Gain = Weight;
		}
	}
};

// A released field can keep travelling after the actor changes state or
// gets stunned. Use its replicated start as identity, including relevancy re-entry.
struct FFieldVoice
{
	TWeakObjectPtr<UAudioComponent> Voice;
	FMothField Field;
	bool bPlayed = false;
	bool bAtEnd = false;

	void Stop()
	{
		if (auto* V = Voice.Get()) V->Stop();
		Field = FMothField{};
		bPlayed = false;
		bAtEnd = false;
	}

	void Receive(const FMothField& Source)
	{
		if (!Source.Kind || (Field.Kind && Source.Start <= Field.Start)) return;
		Stop();
		Field = Source;
	}

	void Update(FBank& Bank, double Now)
	{
		if (!Field.Kind || bAtEnd) return;
		auto* V = Voice.Get();
		if (!V) return;
		const float Age = Field.Age(Now);
		if (Age < 0.f) return;
		const bool bMist = Field.Kind == 4;
		const bool bSong = Field.Kind == 3;
		const float Travel = FMath::Max(.001f, Field.Duration);
		const FVector Center(Field.Origin);
		const FVector Direction = FRotator(0.f, Field.Yaw, 0.f).Vector();
		const FVector Point = bMist ? Center + FVector(0.f, 0.f, 45.f) : Center + Direction * Field.Reach(Now);
		if (Age >= Travel)
		{
			// Keep the short natural decay at the last point. Do not start an expired front.
			if (bPlayed)
			{
				if (bMist) V->Stop();
				else V->SetWorldLocation(Point);
			}
			bAtEnd = true;
			return;
		}
		if (bPlayed)
		{
			if (!bMist) V->SetWorldLocation(Point);
			return;
		}
		const ECue Id = bMist ? ECue::Pollen : bSong ? ECue::AmberWave : ECue::WindFront;
		if (auto* Sound = Bank.Get(Id))
		{
			const float Rate = (bMist ? 2.8f : bSong ? .58f : .36f) / Travel;
			V->SetWorldLocation(Point);
			V->SetSound(Sound);
			V->SetVolumeMultiplier(bMist ? .86f : bSong ? .72f : .74f);
			V->SetPitchMultiplier(Rate);
			V->Play(Age * Rate);
			bPlayed = true;
		}
	}
};
}

struct FCrimsonMothAudio
{
	using ECue = CrimsonMothAudio::ECue;
	TSharedPtr<CrimsonMothAudio::FBank> Bank = CrimsonMothAudio::FBank::Acquire();
	CrimsonMothAudio::FWing Hover, Chase;
	CrimsonMothAudio::FFieldVoice Outward, Follow, Mist;
	TWeakObjectPtr<UAudioComponent> Action;
	uint32 Serial = 0;
	ECue Current = ECue::Count;
	bool bStarted = false;
	float LastPosePhase = -1.f;
	float FallbackPhase = 0.f;
	float PreviousAge = 0.f;
	double PreviousWorldTime = -1.;
	double NextListenerUpdate = 0.;
	bool bNearby = false;

	void StopAction()
	{
		if (bStarted)
			if (auto* V = Action.Get()) V->Stop();
		bStarted = false;
	}

	void StopAll()
	{
		StopAction();
		Hover.Silence();
		Chase.Silence();
		Outward.Stop();
		Follow.Stop();
		Mist.Stop();
	}

	void Wings(UCrimsonAntlerMothAnimInstance* Anim, float Dt)
	{
		const float IdleLen = Anim ? Anim->GetStateClipLength(ECrimsonAntlerMothAnimState::Idle) : 1.6f;
		const float FlyLen = Anim ? Anim->GetStateClipLength(ECrimsonAntlerMothAnimState::FlyForward) : 1.2f;
		const float Hz = Anim ? Anim->WingCyclesPerSecond(IdleLen, FlyLen) : 1.f/1.6f;
		const float Alpha = Anim ? FMath::Clamp(Anim->FlyAlpha, 0.f, 1.f) : 0.f;
		const float Pose = Anim ? FMath::Frac(Anim->IdleTime / IdleLen) : 0.f;
		// Off-camera meshes may skip updates. Keep wingbeats alive and reacquire
		// actual phase when the evaluator resumes, without replaying missed beats.
		const bool bFresh = Anim && Pose != LastPosePhase;
		LastPosePhase = Pose;
		FallbackPhase = bFresh ? Pose : FMath::Frac(FallbackPhase + Dt * Hz);
		constexpr float HoverSeconds = 112941.f/48000.f;
		constexpr float ChaseSeconds = 70588.f/48000.f;
		Hover.ExpectedPhase = FMath::Frac(Hover.ExpectedPhase + Dt * Hover.Pitch / HoverSeconds);
		Chase.ExpectedPhase = FMath::Frac(Chase.ExpectedPhase + Dt * Chase.Pitch / ChaseSeconds);
		Hover.Update(*Bank, ECue::Hover, HoverSeconds, FallbackPhase, Hz, FMath::Sqrt(1.f-Alpha)*.87f, bFresh);
		Chase.Update(*Bank, ECue::Chase, ChaseSeconds, FallbackPhase, Hz, FMath::Sqrt(Alpha)*.94f, bFresh);
	}

	void Pose(const ACrimsonAntlerMoth& Body, uint32 InSerial, bool bFrozen, float Rate, double Now)
	{
		const ECue Id = CrimsonMothAudio::ActionCue(Body.State);
		const bool bControl = Id == ECue::Stun;
		const float MasterRate = bControl ? .85f : .82f;
		const float Age = Body.MotionAge()/MasterRate;
		const float Pitch = Rate/MasterRate;
		const bool bTransition = InSerial != Serial || Current != Id;
		// Server corrections after a hitch may rebase StartServerTime without a new serial.
		const bool bRebased = !bTransition && bStarted && PreviousWorldTime >= 0. &&
			FMath::Abs((Age - PreviousAge) - float(Now - PreviousWorldTime)*Pitch) > .085f;
		PreviousAge = Age;
		PreviousWorldTime = Now;
		if (bTransition || bRebased || bFrozen || !bNearby)
		{
			StopAction();
			Serial = InSerial;
			Current = Id;
		}
		if (Id == ECue::Count || bFrozen || !bNearby || bStarted) return;
		auto* V = Action.Get();
		if (!V) return;
		auto* Sound = Bank->Get(Id);
		if (!Sound) return;
		float Cursor = FMath::Max(0.f, Age);
		// Only the two continuous control poses wrap. USoundWave::Duration
		// can be indefinite for loops so use the actual PCM sample count.
		if (Id == ECue::Stun) Cursor = FMath::Fmod(Cursor, 90353.f/48000.f);
		else if (Id == ECue::Downed) Cursor = FMath::Fmod(Cursor, 93659.f/48000.f);
		else if (Cursor >= Sound->Duration) return;
		V->SetSound(Sound);
		V->SetPitchMultiplier(Pitch);
		V->SetVolumeMultiplier(1.f);
		V->Play(Cursor);
		bStarted = true;
	}
};

void ACrimsonAntlerMoth::GatherAudioPaths(TArray<FSoftObjectPath>& Out)
{
	for (const auto& Path : CrimsonMothAudio::Paths()) Out.AddUnique(Path);
}

void ACrimsonAntlerMoth::StartMothAudio()
{
	UWorld* World = GetWorld();
	if (MothAudio || !World || !World->IsGameWorld() || World->bIsTearingDown ||
		IsRunningDedicatedServer() || GetNetMode() == NM_DedicatedServer) return;
	// No idle or historical death start for settled corpses entering relevance.
	if (StateRep.State == ECrimsonAntlerMothState::Dead &&
		(CurrentSyncedServerTime() - StateRep.StartServerTime) >= 2.f) return;

	using CrimsonMothAudio::MakeVoice;
	MothAudio = MakeShared<FCrimsonMothAudio>();
	auto& A = *MothAudio;
	A.Hover.Voice = MakeVoice(*this, 225.f, 1940.f);
	A.Chase.Voice = MakeVoice(*this, 260.f, 2640.f);
	A.Action = MakeVoice(*this, 330.f, 3430.f);
	A.Outward.Voice = MakeVoice(*this, 310.f, 2340.f, true);
	A.Follow.Voice = MakeVoice(*this, 310.f, 2340.f, true);
	A.Mist.Voice = MakeVoice(*this, 375.f, 1220.f, true);
}

void ACrimsonAntlerMoth::StopMothAudio()
{
	if (MothAudio) MothAudio->StopAll();
	MothAudio.Reset();
}

void ACrimsonAntlerMoth::TickMothAudio(float DeltaSeconds, bool bFrozen)
{
	if (!MothAudio) return;
	using EState = ECrimsonAntlerMothState;
	auto& A = *MothAudio;
	const double Now = CurrentSyncedServerTime();
	const double LocalNow = GetWorld()->GetTimeSeconds();
	const bool bDead = State == EState::Dead;
	if (LocalNow >= A.NextListenerUpdate || StateRep.Serial != A.Serial)
	{
		A.bNearby = UGameplayStatics::AreAnyListenersWithinRange(this, GetActorLocation(), 3880.f);
		A.NextListenerUpdate = LocalNow + .18;
	}
	const bool bFly = State == EState::Idle || State == EState::Chase || State == EState::Returning;
	if (A.bNearby && bFly && !bFrozen && !IsMonsterDead())
	{
		A.Wings(GetMothAnim(), DeltaSeconds);
	}
	else
	{
		A.Hover.Silence();
		A.Chase.Silence();
		A.LastPosePhase = -1.f;
	}

	A.Pose(*this, StateRep.Serial, bFrozen, 1.f, LocalNow);
	if (bDead)
	{
		if (A.Outward.Field.Kind) A.Outward.Stop();
		if (A.Follow.Field.Kind) A.Follow.Stop();
		if (A.Mist.Field.Kind) A.Mist.Stop();
		return;
	}

	// Front #2 may overtake the tail of #1. Neither lives on the actor after release.
	// A field can be close to the listener even when the moth itself is out of earshot.
	if (Front.Kind == 2) A.Follow.Receive(Front);
	else if (Front.Kind == 1 || Front.Kind == 3) A.Outward.Receive(Front);
	if (Pollen.Kind == 4) A.Mist.Receive(Pollen);
	A.Outward.Update(*A.Bank, Now);
	A.Follow.Update(*A.Bank, Now);
	A.Mist.Update(*A.Bank, Now);
}

void ACrimsonAntlerMoth::UpdateMothAlert()
{
	if (!TrackedTarget.IsValid() && State != ECrimsonAntlerMothState::Chase && !IsAttackingState()) return;
	const double Now = CurrentSyncedServerTime();
	if (Now - LastPursuitAudioTime > 6.)
		MulticastMothSound(GetActorLocation(), uint8(CrimsonMothAudio::ECue::Alert), Now);
	LastPursuitAudioTime = Now;
}

void ACrimsonAntlerMoth::NotifyMothContact(const FVector& Point, uint8 SoundKind)
{
	using ECue = CrimsonMothAudio::ECue;
	const uint8 Bit = SoundKind == 2 ? 2 : 1;
	if (!HasAuthority() || (SoundedStrikes & Bit)) return;
	SoundedStrikes |= Bit;
	// Legacy SoundKind 0 is used for both ram and dive. Resolve on authority before
	// the attack can end, not from whatever state an observer sees on RPC arrival.
	const ECue Id = State == ECrimsonAntlerMothState::AttackAntlerRam ? ECue::HornHit : ECue::ClawHit;
	MulticastMothSound(Point, uint8(Id), CurrentSyncedServerTime());
}

void ACrimsonAntlerMoth::NotifyMothHurt()
{
	using ECue = CrimsonMothAudio::ECue;
	const double Now = CurrentSyncedServerTime();
	if (Now < NextHurtAudioTime || IsMonsterDead()) return;
	NextHurtAudioTime = Now + .23;
	const ECue Id = (HurtSoundIndex++ & 1) ? ECue::Hurt2 : ECue::Hurt1;
	MulticastMothSound(GetActorLocation(), uint8(Id), Now);
}

void ACrimsonAntlerMoth::MulticastMothSound_Implementation(FVector_NetQuantize Point, uint8 CueId, double EventTime)
{
	const float Late=FMath::Max(0.f,float(CurrentSyncedServerTime()-EventTime));
	if (!MothAudio || IsMonsterDead() || Late > .32f ||
		!UGameplayStatics::AreAnyListenersWithinRange(this, Point, 3400.f)) return;
	using ECue = CrimsonMothAudio::ECue;
	const ECue Id = ECue(CueId);
	float Gain;
	switch (Id)
	{
	case ECue::Alert: Gain = .89f; break;
	case ECue::HornHit: Gain = .78f; break;
	case ECue::ClawHit: Gain = .74f; break;
	case ECue::Hurt1:
	case ECue::Hurt2: Gain = .82f; break;
	default: return;
	}
	// One host path and one remote path, never play locally in addition to the multicast.
	if (auto* Sound = MothAudio->Bank->Get(Id); Sound && Late<Sound->Duration)
		UGameplayStatics::PlaySoundAtLocation(this, Sound, Point, Gain, 1.f, Late, MothAudio->Bank->TransientField.Get());
}
