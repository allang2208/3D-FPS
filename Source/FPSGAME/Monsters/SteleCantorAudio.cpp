#include "SteleCantorLord.h"

#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "MonsterCombatTuning.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace SteleAudio
{
using EAction = ESteleCantorAction;
enum class ECue : uint8
{
	Idle, Windup, Down, Walk1, Walk2, Walk3, Walk4, Run1, Run2, Run3, Run4,
	Right, RingHit, Backstep, Knockdown, GetUp, RingFall, WideSpray, Pin, Hurt1,
	Hurt2, Stun, Alert, Combo, Left, ClawHit, Flight, Land, Whiff, Catch, Death, Count
};

static const TArray<FSoftObjectPath>& Paths()
{
	static const TArray<FSoftObjectPath> All = []()
	{
		const TCHAR* Names[] = {
			TEXT("Idle"), TEXT("Windup"), TEXT("Down"),
			TEXT("Walk1"), TEXT("Walk2"), TEXT("Walk3"), TEXT("Walk4"),
			TEXT("Run1"), TEXT("Run2"), TEXT("Run3"), TEXT("Run4"),
			TEXT("Right"), TEXT("RingHit"), TEXT("Backstep"), TEXT("Knockdown"),
			TEXT("GetUp"), TEXT("RingFall"), TEXT("WideSpray"), TEXT("Pin"),
			TEXT("Hurt1"), TEXT("Hurt2"), TEXT("Stun"), TEXT("Alert"), TEXT("Combo"),
			TEXT("Left"), TEXT("ClawHit"), TEXT("Flight"), TEXT("Land"), TEXT("Whiff"),
			TEXT("Catch"), TEXT("Death")
		};
		static_assert(UE_ARRAY_COUNT(Names) == int32(ECue::Count));
		TArray<FSoftObjectPath> Result;
		for (const TCHAR* Name : Names)
		{
			Result.Emplace(FString::Printf(TEXT("/Game/Monsters/SteleCantor/Audio/R1/SW_SC_%s.SW_SC_%s"), Name, Name));
		}
		return Result;
	}();
	return All;
}

static ECue Track(EAction A)
{
	switch (A)
	{
	case EAction::Idle: return ECue::Idle;
	case EAction::Stun: return ECue::Stun;
	case EAction::Knockdown: return ECue::Knockdown;
	case EAction::DownLoop: return ECue::Down;
	case EAction::GetUp: return ECue::GetUp;
	case EAction::Death: return ECue::Death;
	case EAction::WideCombo: return ECue::Combo;
	case EAction::WideSweepR: return ECue::Right;
	case EAction::WideSweepL: return ECue::Left;
	case EAction::AbyssSpraySweep: return ECue::WideSpray;
	case EAction::PounceWindup: return ECue::Windup;
	case EAction::PounceFlight: return ECue::Flight;
	case EAction::PouncePinSpray: return ECue::Pin;
	case EAction::PounceBackstep: return ECue::Backstep;
	case EAction::PounceWhiff: return ECue::Whiff;
	default: return ECue::Count; // Foot plants and confirmed hits have separate voices.
	}
}

static float LoopSeconds(ECue Id)
{
	// SoundWave duration can be indefinite on looping sounds. Use the R1 PCM frame counts.
	switch (Id)
	{
	case ECue::Idle: return 307200.f / 48000.f;
	case ECue::Stun: return 115200.f / 48000.f;
	case ECue::Down: return 96000.f / 48000.f;
	default: return 0.f;
	}
}

static UAudioComponent* Voice(ASteleCantorLord& Owner, float Radius, float Falloff)
{
	UAudioComponent* V = NewObject<UAudioComponent>(&Owner);
	V->bAutoActivate = false;
	V->bAutoDestroy = false;
	V->bStopWhenOwnerDestroyed = true;
	V->SetupAttachment(Owner.GetMesh(), TEXT("neck_01"));
	V->bAllowSpatialization = true;
	V->bOverrideAttenuation = true;
	V->AttenuationOverrides.bSpatialize = true;
	V->AttenuationOverrides.bAttenuate = true;
	V->AttenuationOverrides.AttenuationShapeExtents = FVector(Radius, 0.f, 0.f);
	V->AttenuationOverrides.FalloffDistance = Falloff;
	V->RegisterComponent();
	return V;
}
}

struct FSteleCantorAudio
{
	using ECue = SteleAudio::ECue;
	TWeakObjectPtr<UAudioComponent> Body;
	TWeakObjectPtr<UAudioComponent> Action;
	uint16 Serial = 0;
	uint8 Step = 0;
	bool bInitialised = false;
	bool bStarted = false;
	bool bListening = false;
	bool bRingPlayed = false;
	bool bNearby = false;
	float LastStepSample = 0.f;
	double NextNearUpdate = 0.;
	double AudioOrigin = 0.;
	double LastFootAt = -100.;

	void LeaveAction()
	{
		if (auto* V = Action.Get(); V && V->IsPlaying()) V->Stop();
		if (auto* V = Body.Get(); V && V->IsPlaying()) V->FadeOut(.068f, 0.f);
		bStarted = false;
	}
};

void ASteleCantorLord::GatherCantorAudio(TArray<FSoftObjectPath>& Paths)
{
	for (const FSoftObjectPath& Path : SteleAudio::Paths()) Paths.AddUnique(Path);
}

void ASteleCantorLord::BindCantorAudio()
{
	// This actor already has an asynchronous encounter load. Retain its results before
	// releasing that handle. A replica first seen as a corpse must never replay the fall.
	if (CantorAudio || IsMonsterDead() || !GetWorld() || !GetWorld()->IsGameWorld() ||
		GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	CantorSounds.Reserve(int32(SteleAudio::ECue::Count));
	for (const auto& Path : SteleAudio::Paths())
	{
		CantorSounds.Add(Cast<USoundBase>(Path.ResolveObject()));
	}
	CantorAttenuation = NewObject<USoundAttenuation>(this);
	auto& Att = CantorAttenuation->Attenuation;
	Att.bSpatialize = true;
	Att.bAttenuate = true;
	Att.AttenuationShapeExtents = FVector(265.f, 0.f, 0.f);
	Att.FalloffDistance = 3010.f;
	CantorAudio = MakeShared<FSteleCantorAudio>();
	CantorAudio->Body = SteleAudio::Voice(*this, 195.f, 1670.f);
	CantorAudio->Action = SteleAudio::Voice(*this, 340.f, 3550.f);
}

void ASteleCantorLord::StopCantorAudio()
{
	if (!CantorAudio) return;
	WatchRingContact(false);
	if (auto* V = CantorAudio->Body.Get()) V->Stop();
	if (auto* V = CantorAudio->Action.Get()) V->Stop();
	CantorAudio.Reset();
	CantorSounds.Reset();
	CantorAttenuation = nullptr;
}

void ASteleCantorLord::PlayCantorAt(uint8 CueId, const FVector& Where, float Gain, float Offset)
{
	if (!CantorAudio || !CantorAttenuation || !CantorSounds.IsValidIndex(CueId) ||
		!UGameplayStatics::AreAnyListenersWithinRange(this, Where, 3325.f)) return;
	USoundBase* Wave = CantorSounds[CueId].Get();
	if (!Wave || Offset >= Wave->Duration) return;
	UGameplayStatics::PlaySoundAtLocation(this, Wave, Where, Gain, 1.f, FMath::Max(0.f, Offset), CantorAttenuation);
}

void ASteleCantorLord::PresentCantorAudio(float Age, float SampleAge, float Length)
{
	using namespace SteleAudio;
	if (!CantorAudio) return;
	FSteleCantorAudio& S = *CantorAudio;
	const EAction A = Motion.Action;
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bNew = !S.bInitialised || S.Serial != Motion.Serial;
	if (bNew)
	{
		S.LeaveAction();
		S.bInitialised = true;
		S.Serial = Motion.Serial;
		S.LastStepSample = SampleAge;
		// Catch follows the successful pin state (including midair capture). There is no
		// second RPC, nor a fake heavy landing for a failed pre-launch line-of-sight check.
		if (A == EAction::PouncePinSpray && Age < .28f)
		{
			const FVector Point = FVector(Motion.Origin) + FRotator(0.f, Motion.Yaw, 0.f).Vector()*112.f + FVector(0.f,0.f,35.f);
			PlayCantorAt(uint8(ECue::Catch), Point, 1.f, Age);
		}
	}

	if (bNew || Now >= S.NextNearUpdate)
	{
		S.NextNearUpdate = Now + .18;
		S.bNearby = UGameplayStatics::AreAnyListenersWithinRange(this, GetActorLocation(), 4060.f);
	}

	if (A == EAction::Walk || A == EAction::Chase)
	{
		const bool bRun = A == EAction::Chase;
		const float Previous = S.LastStepSample;
		S.LastStepSample = SampleAge;
		auto* Move = GetCharacterMovement();
		if (!S.bNearby || bNew || SampleAge <= Previous || SampleAge - Previous > .24f ||
			!Move || !Move->IsMovingOnGround() || GetVelocity().SizeSquared2D() < 625.f || Now - S.LastFootAt < .18) return;

		// Already rate-corrected in Present. Count crossings, including the loop boundary,
		// instead of ticking a second clock or replaying plants missed before joining.
		const float Left = (bRun ? 24.f : 37.f) / 60.f;
		const float Right = (bRun ? 51.f : 81.f) / 60.f;
		auto Crossed = [Previous, SampleAge, Length](float At)
		{
			return FMath::FloorToInt((SampleAge-At)/Length) > FMath::FloorToInt((Previous-At)/Length);
		};
		const bool bLeft = Crossed(Left);
		if (!bLeft && !Crossed(Right)) return;
		S.LastFootAt = Now;
		const uint8 Id = uint8(bRun ? ECue::Run1 : ECue::Walk1) + (S.Step++ & 3);
		const FVector Foot = GetActorLocation() - FVector(0.f, 0.f, 105.f) + GetActorRightVector()*(bLeft ? -28.f : 28.f);
		PlayCantorAt(Id, Foot, bRun ? .98f : .88f);
		return;
	}

	const ECue Id = Track(A);
	if (Id == ECue::Count) return;
	const float Loop = LoopSeconds(Id);
	if (!S.bNearby)
	{
		if (S.bStarted) S.LeaveAction();
		return;
	}
	UAudioComponent* V = Loop > 0.f ? S.Body.Get() : S.Action.Get();
	USoundBase* Wave = CantorSounds[int32(Id)].Get();
	if (!V || !Wave) return;

	// DNW2 uses server age. DownLoop holds the last pose, but its breathing must advance.
	// The R1 flight WAV is 0.62 s while the FBX is 0.70 s. Fit only that stem to the
	// replicated trajectory; keep fixed pitch on every timed strike and liquid burst.
	const bool bFluid = Id == ECue::WideSpray || Id == ECue::Pin;
	float Cursor = (bFluid || Id == ECue::Down) ? Age : SampleAge;
	float Speed = 1.f;
	if (Id == ECue::Flight)
	{
		Cursor = .62f * FMath::Clamp(SampleAge / Length, 0.f, 1.f);
		Speed = .62f / FMath::Max(.35f, Motion.FlightSeconds);
	}
	if (Id == ECue::Death && Motion.bImmediateRagdoll)
	{
		Cursor = FMath::Max(Cursor, Length * FMath::Min(.44f, MonsterCombatTuning::DeathAnimationFraction));
	}
	if (Loop <= 0.f && Cursor >= Wave->Duration) return;
	if (S.bStarted)
	{
		const float Drift = Cursor - float(Now - S.AudioOrigin)*Speed;
		// Motion.ElapsedMs replicates every 220 ms even on the same serial. Do not
		// restart an action on that heartbeat. Only seek forward on a true correction.
		if (Loop > 0.f ? (V->IsPlaying() && FMath::Abs(Drift) < .12f) : Drift < .11f) return;
	}
	V->Stop();
	V->SetSound(Wave);
	V->SetPitchMultiplier(Speed);
	V->SetVolumeMultiplier(Id == ECue::Idle ? .85f : 1.f);
	S.AudioOrigin = Now - Cursor/Speed;
	if (Loop > 0.f)
		V->FadeIn(.075f, 1.f, FMath::Fmod(Cursor, Loop));
	else
		V->Play(Cursor);
	S.bStarted = true;
}

void ASteleCantorLord::UpdateCantorAlert(double Now)
{
	if (!Target.IsValid() && Motion.Action != ESteleCantorAction::Chase && !IsAttackAction(Motion.Action)) return;
	if (Now - LastAudioPursuit > 6.)
	{
		MulticastCantorSound(uint8(SteleAudio::ECue::Alert), GetActorLocation() + FVector(0.f,0.f,98.f), Now);
	}
	LastAudioPursuit = Now;
}

void ASteleCantorLord::NotifyCantorHurt()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	const double Now = Clock();
	if (Now < NextHurtAudio) return;
	NextHurtAudio = Now + .24;
	const auto Id = (HurtAudioIndex++ & 1) ? SteleAudio::ECue::Hurt2 : SteleAudio::ECue::Hurt1;
	MulticastCantorSound(uint8(Id), GetActorLocation(), Now);
}

void ASteleCantorLord::NotifyCantorContact(const FVector& Where, bool bClaw)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	const auto Id = bClaw ? SteleAudio::ECue::ClawHit : SteleAudio::ECue::RingHit;
	MulticastCantorSound(uint8(Id), Where, Clock());
}

void ASteleCantorLord::NotifyCantorLanding(const FVector& Where)
{
	if (!HasAuthority() || !bAwaitPounceLanding || IsMonsterDead()) return;
	bAwaitPounceLanding = false;
	MulticastCantorSound(uint8(SteleAudio::ECue::Land), Where, Clock());
}

void ASteleCantorLord::MulticastCantorSound_Implementation(uint8 CueId, FVector_NetQuantize Where, double ServerAt)
{
	if (!CantorAudio || IsMonsterDead()) return;
	// RPCs may precede the next Motion. Use the server clock, not the old pose's elapsed time.
	const AGameStateBase* GS = GetWorld()->GetGameState();
	const double Now = GS ? GS->GetServerWorldTimeSeconds() : Clock();
	const float Late=FMath::Max(0.f,float(Now-ServerAt));
	if (Late > .30f) return;
	using ECue = SteleAudio::ECue;
	float Gain;
	switch (ECue(CueId))
	{
	case ECue::ClawHit: Gain = .89f; break;
	case ECue::RingHit: Gain = .86f; break;
	case ECue::Land: Gain = 1.f; break;
	case ECue::Alert: Gain = .90f; break;
	case ECue::Hurt1:
	case ECue::Hurt2: Gain = .82f; break;
	default: return;
	}
	PlayCantorAt(CueId, Where, Gain, Late);
}

void ASteleCantorLord::WatchRingContact(bool bEnable)
{
	if (!CantorAudio || CantorAudio->bListening == bEnable) return;
	USkeletalMeshComponent* MeshComp = GetMesh();
	if (!MeshComp) return;
	// ring_forearm_r is deliberately excluded from the 18-body ragdoll. Listen
	// only to its existing right forearm and hand, never add a body that props it up.
	if (bEnable)
	{
		if (CantorAudio->bRingPlayed) return;
		MeshComp->OnComponentHit.AddUniqueDynamic(this, &ASteleCantorLord::OnRingContact);
	}
	else
	{
		MeshComp->OnComponentHit.RemoveDynamic(this, &ASteleCantorLord::OnRingContact);
	}
	MeshComp->SetBodyNotifyRigidBodyCollision(bEnable, TEXT("lowerarm_r"));
	MeshComp->SetBodyNotifyRigidBodyCollision(bEnable, TEXT("hand_r"));
	CantorAudio->bListening = bEnable;
}

void ASteleCantorLord::OnRingContact(UPrimitiveComponent* Part, AActor* Other, UPrimitiveComponent* OtherPart,
	FVector NormalImpulse, const FHitResult& Hit)
{
	if (!CantorAudio || CantorAudio->bRingPlayed || !CantorAudio->bListening ||
		Motion.Action != ESteleCantorAction::Death || Part != GetMesh() || Other == this ||
		!Hit.bBlockingHit || Hit.ImpactNormal.Z < .30f) return;
	if (!Hit.MyBoneName.IsNone() && Hit.MyBoneName != TEXT("lowerarm_r") && Hit.MyBoneName != TEXT("hand_r")) return;
	if (Hit.MyBoneName.IsNone() && FVector::DistSquared(Hit.ImpactPoint, GetMesh()->GetBoneLocation(TEXT("lowerarm_r"))) > FMath::Square(86.)) return;
	CantorAudio->bRingPlayed = true;
	PlayCantorAt(uint8(SteleAudio::ECue::RingFall), Hit.ImpactPoint, .87f);
}
