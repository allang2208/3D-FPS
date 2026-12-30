#include "CandleHuskMonster.h"
#include "LanternHuskArcaneOrb.h"
#include "FatZombieAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace HuskSound
{
enum class ECue : uint8
{
	Idle, Alert, Step1, Step2, Step3, Step4, Run1, Run2, Run3, Run4,
	Sweep, Double, Charge, Touch, HeavyTouch, OrbCast, OrbFlight, OrbBreak,
	Hurt1, Hurt2, Death, Drop,
	LampIdle, LampAlert, Rattle, Axe, Hook, CastOrb, LampHurt1, LampHurt2, LampDeath, Cage, Count
};

static const TArray<FSoftObjectPath>& Paths()
{
	static const TArray<FSoftObjectPath> All = []()
	{
		const TCHAR* Keys[] = {
			TEXT("Idle"), TEXT("Alert"), TEXT("Step1"), TEXT("Step2"), TEXT("Step3"), TEXT("Step4"),
			TEXT("Run1"), TEXT("Run2"), TEXT("Run3"), TEXT("Run4"), TEXT("Sweep"), TEXT("Double"),
			TEXT("Charge"), TEXT("Touch"), TEXT("HeavyTouch"), TEXT("OrbCast"), TEXT("OrbFlight"),
			TEXT("OrbBreak"), TEXT("Hurt1"), TEXT("Hurt2"), TEXT("Death"), TEXT("Drop"),
			TEXT("Idle"), TEXT("Alert"), TEXT("Rattle"), TEXT("Axe"), TEXT("Hook"), TEXT("Cast"),
			TEXT("Hurt1"), TEXT("Hurt2"), TEXT("Death"), TEXT("Cage")
		};
		static_assert(UE_ARRAY_COUNT(Keys) == int32(ECue::Count));
		TArray<FSoftObjectPath> Result;
		for (const TCHAR* Key : Keys)
		{
			const TCHAR* Prefix = Result.Num() < int32(ECue::LampIdle)
				? TEXT("/Game/Monsters/CandleHusk/Audio/R1/SW_CH_")
				: TEXT("/Game/Monsters/LanternHusk/Audio/R1/SW_LH_");
			const FString Name = FString(Prefix) + Key;
			Result.Emplace(Name + TEXT(".") + FPackageName::GetShortName(Name));
		}
		return Result;
	}();
	return All;
}

// Keep the two profiles separate. Both reference the same twelve approved CH waves.
static const TArray<FSoftObjectPath>& BodyPaths(bool bCandelabra)
{
	static const TArray<FSoftObjectPath> Polearm = []()
	{
		TArray<FSoftObjectPath> Result;
		Result.Append(Paths().GetData(), int32(ECue::LampIdle));
		return Result;
	}();
	static const TArray<FSoftObjectPath> Lantern = []()
	{
		TArray<FSoftObjectPath> Result;
		for (int32 I = 0; I < int32(ECue::Count); ++I)
		{
			const ECue Id = ECue(I);
			if ((Id >= ECue::Step1 && Id <= ECue::Run4) || Id == ECue::Touch || Id == ECue::HeavyTouch ||
				Id == ECue::OrbFlight || Id == ECue::OrbBreak || Id >= ECue::LampIdle)
			{
				Result.Add(Paths()[I]);
			}
		}
		return Result;
	}();
	return bCandelabra ? Polearm : Lantern;
}

static bool Local(const UWorld* World)
{
	if (!World || !World->IsGameWorld() || World->bIsTearingDown ||
		World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return false;
	const UGameInstance* GI = World->GetGameInstance();
	return !GI || !GI->IsDedicatedServerInstance();
}

static USoundBase* Wave(ECue Id)
{
	return Cast<USoundBase>(Paths()[int32(Id)].ResolveObject());
}

// One pin for the active group, released with the last body/projectile. No loads on attack or impact.
struct FBank
{
	TSharedPtr<FStreamableHandle> Pin;
	TStrongObjectPtr<USoundAttenuation> NearField, CombatField;

	explicit FBank(bool bCandelabra)
	{
		Pin = UAssetManager::GetStreamableManager().RequestAsyncLoad(
			BodyPaths(bCandelabra), FStreamableDelegate(), FStreamableManager::AsyncLoadHighPriority);
		auto Make = [](float Radius, float Distance)
		{
			auto* A = NewObject<USoundAttenuation>(GetTransientPackage());
			A->Attenuation.bSpatialize = true;
			A->Attenuation.bAttenuate = true;
			A->Attenuation.AttenuationShapeExtents = FVector(Radius, 0, 0);
			A->Attenuation.FalloffDistance = Distance;
			return A;
		};
		NearField.Reset(Make(105.f, 1120.f));
		CombatField.Reset(Make(185.f, 2150.f));
	}

	static TSharedPtr<FBank> Acquire(bool bCandelabra)
	{
		static TWeakPtr<FBank> Polearm, Lantern;
		TWeakPtr<FBank>& Shared = bCandelabra ? Polearm : Lantern;
		if (TSharedPtr<FBank> Current = Shared.Pin()) return Current;
		auto Result = MakeShared<FBank>(bCandelabra);
		Shared = Result;
		return Result;
	}

	void At(AActor& Actor, ECue Id, const FVector& Point, float Volume, bool bNear = false, float Offset = 0.f) const
	{
		if (!Local(Actor.GetWorld()) ||
			!UGameplayStatics::AreAnyListenersWithinRange(&Actor, Point, bNear ? 1250.f : 2360.f)) return;
		if (USoundBase* Sound = Wave(Id); Sound && Offset<Sound->Duration)
		{
			UGameplayStatics::PlaySoundAtLocation(&Actor, Sound, Point, Volume, 1.f, Offset,
				bNear ? NearField.Get() : CombatField.Get());
		}
	}
};

// A projectile can briefly outlive its owner or arrive before the owner's first update.
static void PlayOrbBreak(AActor& Host, const FVector& Point, float Offset=0.f)
{
	if (!Local(Host.GetWorld()) || !UGameplayStatics::AreAnyListenersWithinRange(&Host, Point, 2360.f)) return;
	USoundBase* Sound = Wave(ECue::OrbBreak);
	if (!Sound || Offset>=Sound->Duration) return;
	static TStrongObjectPtr<USoundAttenuation> Field;
	if (!Field.IsValid())
	{
		Field.Reset(NewObject<USoundAttenuation>(GetTransientPackage()));
		Field->Attenuation.bAttenuate = true;
		Field->Attenuation.bSpatialize = true;
		Field->Attenuation.AttenuationShapeExtents = FVector(185.f, 0.f, 0.f);
		Field->Attenuation.FalloffDistance = 2150.f;
	}
	UGameplayStatics::PlaySoundAtLocation(&Host, Sound, Point, .86f, 1.f, Offset, Field.Get());
}

static UAudioComponent* MakeVoice(AActor& Actor, float Radius, float Distance, float Z)
{
	auto* V = NewObject<UAudioComponent>(&Actor);
	V->bAutoActivate = false;
	V->bAutoDestroy = false;
	V->bStopWhenOwnerDestroyed = true;
	V->SetupAttachment(Actor.GetRootComponent());
	V->SetRelativeLocation(FVector(0.f, 0.f, Z));
	V->bAllowSpatialization = true;
	V->bOverrideAttenuation = true;
	V->AttenuationOverrides.bAttenuate = true;
	V->AttenuationOverrides.bSpatialize = true;
	V->AttenuationOverrides.AttenuationShapeExtents = FVector(Radius, 0, 0);
	V->AttenuationOverrides.FalloffDistance = Distance;
	V->RegisterComponent();
	return V;
}

static ECue AttackSound(ELanternHuskAttackKind Kind, bool bCandelabra)
{
	switch (Kind)
	{
	case ELanternHuskAttackKind::LeftAxeCleave: return ECue::Axe;
	case ELanternHuskAttackKind::RightHookSlash: return bCandelabra ? ECue::Sweep : ECue::Hook;
	case ELanternHuskAttackKind::CandleBurstDoubleThrust: return ECue::Double;
	case ELanternHuskAttackKind::CandleChargeThrustC3:
	case ELanternHuskAttackKind::CandleChargeThrustC4: return ECue::Charge;
	case ELanternHuskAttackKind::HeadArcaneOrb: return bCandelabra ? ECue::OrbCast : ECue::CastOrb;
	default: return ECue::Count;
	}
}
}

struct FHuskAudio
{
	using ECue = HuskSound::ECue;
	explicit FHuskAudio(bool bPolearm) : bCandelabra(bPolearm), Bank(HuskSound::FBank::Acquire(bPolearm)) {}
	const bool bCandelabra;
	TSharedPtr<HuskSound::FBank> Bank;
	TWeakObjectPtr<UAudioComponent> Idle, Action;
	TWeakObjectPtr<UAnimSequence> LastGait;
	double ActionStamp = -1.;
	double LastStepTime = -100.;
	double NextIdleUpdate = 0.;
	double NextRattle = 0.;
	bool bListeningForCage = false;
	float PreviousTime = -1.f;
	float LastGaitPhase = -1.f;
	uint8 ActionSerial = 0;
	uint8 StepIndex = 0;
	bool bActionPlayed = false;
	bool bDeathStarted = false;
	bool bDropPlayed = false;

	void StopAction()
	{
		if (auto* V = Action.Get(); V && V->IsPlaying()) V->Stop();
		PreviousTime = -1.f;
	}

	void Step(ALanternHuskMonster& Body, bool bRun, bool bCombatStep)
	{
		auto* Move = Body.GetCharacterMovement();
		if (!Move || !Move->IsMovingOnGround()) return;
		const double Now = Body.GetWorld()->GetTimeSeconds();
		if (Now - LastStepTime < .115) return;
		LastStepTime = Now;
		StepIndex = (StepIndex + 1) & 3;
		const ECue Id = ECue(int32(bRun ? ECue::Run1 : ECue::Step1) + StepIndex);
		Bank->At(Body, Id, Body.GetActorLocation() - FVector(0.f, 0.f, 80.f),
			bCombatStep ? .43f : (bRun ? .83f : .76f), true);
	}

	void Gait(ALanternHuskMonster& Body, UFatZombieAnimInstance* Anim, bool bRun)
	{
		if (!Anim || !Anim->ActiveClip || !Anim->bLooping || Body.GetVelocity().SizeSquared2D() < 400.f)
		{
			LastGait.Reset();
			return;
		}
		UAnimSequence* Clip = Anim->ActiveClip.Get();
		const float Length = Clip->GetPlayLength();
		if (Length < .1f) return;
		// 60 fps planted foot keys in the final grounded FBXs. Track actual animation phase,
		// including its saved loop time and smoothed play rate after a walk/run transition.
		const float Phase = Anim->ClipTime / Length;
		if (LastGait.Get() == Clip && Phase != LastGaitPhase)
		{
			auto Crossed = [this, Phase](float Mark)
			{
				return LastGaitPhase <= Phase ? LastGaitPhase < Mark && Phase >= Mark
					: LastGaitPhase < Mark || Phase >= Mark;
			};
			const float Advance = Phase >= LastGaitPhase ? Phase - LastGaitPhase : 1.f + Phase - LastGaitPhase;
			if (Advance < .24f)
			{
				const bool bPlant = bCandelabra
					? (bRun ? Crossed(23.f/93.f) || Crossed(46.f/93.f) || Crossed(69.f/93.f) || Crossed(92.f/93.f)
						: Crossed(1.f/75.f) || Crossed(39.f/75.f))
					: (bRun ? Crossed(17.f/68.f) || Crossed(36.f/68.f) || Crossed(51.f/68.f) || Crossed(66.f/68.f)
						: Crossed(9.f/75.f) || Crossed(44.f/75.f));
				if (bPlant) Step(Body, bRun, false);

				// The loose top ring swings after a foot plant. Use its strongest authored
				// relative rotation in each locomotion cycle; attack clips have their own metal layer.
				if (!bCandelabra && Crossed(bRun ? 22.f/68.f : 26.f/75.f))
				{
					const double Now = Body.GetWorld()->GetTimeSeconds();
					if (Now >= NextRattle && Body.GetCharacterMovement()->IsMovingOnGround())
					{
						NextRattle = Now + .82;
						Bank->At(Body, ECue::Rattle, Body.GetMesh()->GetSocketLocation(TEXT("lantern_finial")),
							bRun ? .55f : .47f, true);
					}
				}
			}
		}
		LastGait = Clip;
		LastGaitPhase = Phase;
	}

	void Attack(ALanternHuskMonster& Body, const FLanternHuskActionCue& Cue, ELanternHuskAttackKind Kind,
		float Age, float Length)
	{
		const ECue Id = HuskSound::AttackSound(Kind, bCandelabra);
		if (Cue.StartServerTime < 0. || Id == ECue::Count || Age >= Length)
		{
			StopAction();
			return;
		}
		if (ActionStamp != Cue.StartServerTime || ActionSerial != Cue.Serial)
		{
			StopAction();
			ActionStamp = Cue.StartServerTime;
			ActionSerial = Cue.Serial;
			bActionPlayed = false;
		}
		if (!bActionPlayed)
		{
			if (UAudioComponent* V = Action.Get())
			{
				if (USoundBase* Sound = HuskSound::Wave(Id))
				{
					bActionPlayed = true;
					if (Age < Sound->Duration)
					{
						V->SetSound(Sound);
						V->SetPitchMultiplier(1.f);
						V->Play(FMath::Max(0.f, Age));
					}
				}
			}
		}
		// Never catch up old footfalls on initial replication or a large phase correction.
		if (PreviousTime >= 0.f && Age > PreviousTime && Age - PreviousTime < .14f)
		{
			auto Plant = [this, Age](float T) { return PreviousTime < T && Age >= T; };
			bool bPlant = false;
			if (Id == ECue::Axe) bPlant = Plant(.55f);
			if (Id == ECue::Sweep) bPlant = Plant(.25f) || Plant(1.05f);
			if (Id == ECue::Double) bPlant = Plant(.22f) || Plant(.36f) || Plant(.65f) ||
				Plant(.79f) || Plant(1.38f) || Plant(1.66f);
			if (Id == ECue::Charge)
			{
				// C3 and C4 have opposite lead legs but the same six sprint beats and two brake steps.
				bPlant = Plant(.15f) || Plant(2.f) || Plant(2.21f);
				for (int32 I = 1; I <= 6; ++I) bPlant |= Plant(.22f + .24f * I);
			}
			if (bPlant) Step(Body, Id == ECue::Charge, true);
		}
		PreviousTime = Age;
	}
};

struct FHuskOrbAudio
{
	// The orb outlives its caster and only needs these two shared cues.
	TSharedPtr<FStreamableHandle> Pin;
	FHuskOrbAudio()
	{
		using namespace HuskSound;
		const TArray<FSoftObjectPath> Shared = { Paths()[int32(ECue::OrbFlight)], Paths()[int32(ECue::OrbBreak)] };
		Pin = UAssetManager::GetStreamableManager().RequestAsyncLoad(Shared, FStreamableDelegate(), FStreamableManager::AsyncLoadHighPriority);
	}
	TWeakObjectPtr<UAudioComponent> Voice;
	bool bStarted = false;
};

void ALanternHuskMonster::GatherHuskSounds(TArray<FSoftObjectPath>& Out, bool bCandelabra)
{
	for (const FSoftObjectPath& P : HuskSound::BodyPaths(bCandelabra)) Out.AddUnique(P);
}

void ALanternHuskMonster::StartHuskAudio()
{
	if (!HuskSound::Local(GetWorld()) || IsMonsterDead() || HuskAudio) return;
	HuskAudio = MakeShared<FHuskAudio>(IsA<ACandleHuskMonster>());
	HuskAudio->Idle = HuskSound::MakeVoice(*this, 95.f, 840.f, 48.f);
	HuskAudio->Action = HuskSound::MakeVoice(*this, 170.f, 2230.f, 32.f);
	HuskAudio->StepIndex = uint8(GetUniqueID() & 3);
}

void ALanternHuskMonster::StopHuskAudio(bool bDying)
{
	if (!HuskAudio) return;
	HuskAudio->StopAction();
	if (auto* V = HuskAudio->Idle.Get()) V->Stop();
	if (!bDying)
	{
		HuskAudio.Reset();
		return;
	}
	// BeginPlay skips already replicated corpses. Use the very same edge that starts the death clip.
	if (HuskAudio->bDeathStarted) return;
	HuskAudio->bDeathStarted = true;
	const auto Id = HuskAudio->bCandelabra ? HuskSound::ECue::Death : HuskSound::ECue::LampDeath;
	HuskAudio->Bank->At(*this, Id, GetActorLocation(), 1.f);
}

void ALanternHuskMonster::UpdateHuskAudio(bool bControlled)
{
	using ECue = HuskSound::ECue;
	if (IsMonsterDead()) return;
	const ELanternHuskState Mode = GetMonsterState();
	const bool bAttacking = Mode == ELanternHuskState::Attack;
	if (HasAuthority() && !bControlled && (Mode == ELanternHuskState::Chase || bAttacking))
	{
		const double Now = ServerClock();
		// Don't bark between chained moves or every time AI briefly stops to face a target.
		if (Now - LastPursuitTime > 6.)
			MulticastHuskSound(uint8(ECue::Alert), GetActorLocation(), Now);
		LastPursuitTime = Now;
	}
	if (!HuskAudio || HuskAudio->bDeathStarted) return;
	auto& S = *HuskAudio;
	if (bAttacking && !bControlled)
	{
		S.Attack(*this, GetHuskActionCue(), GetActiveAttackKind(), GetStateElapsed(), GetDurationFor(GetActiveAttackKind()));
	}
	else if (S.PreviousTime >= 0.f)
	{
		S.StopAction();
		if (bAttacking) S.bActionPlayed = false; // resume only at the surviving animation time
	}
	auto* Anim = GetLanternAnimInstance();
	const bool bMovingState = Mode == ELanternHuskState::Chase || Mode == ELanternHuskState::Returning ||
		Mode == ELanternHuskState::Idle;
	if (bMovingState && !bControlled && Anim && (Anim->ActiveClip == WalkClip || Anim->ActiveClip == ChaseClip))
		S.Gait(*this, Anim, Anim->ActiveClip == ChaseClip);
	else
		S.LastGait.Reset();

	const double Now = GetWorld()->GetTimeSeconds();
	if (auto* V = S.Idle.Get())
	{
		const bool bRest = bMovingState && !bControlled && GetVelocity().SizeSquared2D() < 400.f;
		if (!bRest)
		{
			if (V->IsPlaying() && V->GetPlayState() != EAudioComponentPlayState::FadingOut)
				V->FadeOut(.085f, 0.f);
		}
		else if (Now >= S.NextIdleUpdate)
		{
			S.NextIdleUpdate = Now + .24;
			if (!UGameplayStatics::AreAnyListenersWithinRange(this, GetActorLocation(), 940.f))
			{
				if (V->IsPlaying()) V->FadeOut(.14f, 0.f);
			}
			else if (!V->IsPlaying())
			{
				if (auto* Sound = HuskSound::Wave(S.bCandelabra ? ECue::Idle : ECue::LampIdle))
				{
					V->SetSound(Sound);
					// B_Idle contains two authored 3.60 s cycles; pin the accents to the local idle pose.
					const float Offset = S.bCandelabra
						? float(FMath::Fmod(Now + (GetUniqueID()%37)*.37, 5.))
						: ((Anim && Anim->ActiveClip == IdleClip ? Anim->ClipTime : 0.f) + ((GetUniqueID() & 1) ? 3.6f : 0.f));
					V->FadeIn(.18f, .80f, Offset);
				}
			}
		}
	}
}

void ALanternHuskMonster::SoundHuskHurt()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	const double Now = ServerClock();
	if (Now < NextHurtSound) return;
	NextHurtSound = Now + .22;
	const auto Id = (HurtVariant++ & 1) ? HuskSound::ECue::Hurt2 : HuskSound::ECue::Hurt1;
	MulticastHuskSound(uint8(Id), GetActorLocation(), Now);
}

void ALanternHuskMonster::SoundMeleeContact(const FVector& Point, bool bHeavy)
{
	if (!HasAuthority() || bContactSoundSent) return;
	bContactSoundSent = true;
	const auto Id = bHeavy ? HuskSound::ECue::HeavyTouch : HuskSound::ECue::Touch;
	MulticastHuskSound(uint8(Id), Point, ServerClock());
}

void ALanternHuskMonster::NotifyHuskOrbImpact(const FVector& Point)
{
	if (HasAuthority()) MulticastHuskSound(uint8(HuskSound::ECue::OrbBreak), Point, ServerClock());
}

void ALanternHuskMonster::MulticastHuskSound_Implementation(uint8 SoundId, FVector_NetQuantize Point, double EventTime)
{
	using ECue = HuskSound::ECue;
	if (!HuskSound::Local(GetWorld()) || SoundId >= uint8(ECue::Count)) return;
	ECue Id = ECue(SoundId);
	const float Late=FMath::Max(0.f,float(ServerClock()-EventTime));
	if (Late > .32f) return;
	if (Id == ECue::OrbBreak)
	{
		HuskSound::PlayOrbBreak(*this, Point, Late);
		return;
	}
	if (!HuskAudio || IsMonsterDead()) return;
	const float Gain = Id == ECue::Alert ? .72f : (Id == ECue::Touch ? .66f : .86f);
	if (!HuskAudio->bCandelabra)
	{
		if (Id == ECue::Alert) Id = ECue::LampAlert;
		else if (Id == ECue::Hurt1) Id = ECue::LampHurt1;
		else if (Id == ECue::Hurt2) Id = ECue::LampHurt2;
	}
	HuskAudio->Bank->At(*this, Id, Point, Gain, false, Late);
}

void ALanternHuskMonster::ListenForLanternContact(bool bListen)
{
	if (!HuskAudio || HuskAudio->bCandelabra || HuskAudio->bListeningForCage == bListen) return;
	USkeletalMeshComponent* MeshComp = GetMesh();
	if (!MeshComp) return;
	// PA_LanternHusk uses its enlarged head body for the cage. The finial is cosmetic.
	if (bListen)
	{
		if (!HuskAudio->bDeathStarted || HuskAudio->bDropPlayed || !MeshComp->GetBodyInstance(TEXT("head"))) return;
		MeshComp->OnComponentHit.AddUniqueDynamic(this, &ALanternHuskMonster::OnLanternContact);
	}
	else
	{
		MeshComp->OnComponentHit.RemoveDynamic(this, &ALanternHuskMonster::OnLanternContact);
	}
	MeshComp->SetBodyNotifyRigidBodyCollision(bListen, TEXT("head"));
	HuskAudio->bListeningForCage = bListen;
}

void ALanternHuskMonster::OnLanternContact(UPrimitiveComponent* Part, AActor* Other, UPrimitiveComponent* OtherPart,
	FVector NormalImpulse, const FHitResult& Hit)
{
	if (!HuskAudio || !HuskAudio->bListeningForCage || HuskAudio->bDropPlayed ||
		Part != GetMesh() || Other == this || !Hit.bBlockingHit) return;
	if (!Hit.MyBoneName.IsNone() && Hit.MyBoneName != TEXT("head")) return;
	if (Hit.MyBoneName.IsNone() && FVector::DistSquared(Hit.ImpactPoint, GetMesh()->GetBoneLocation(TEXT("head"))) > FMath::Square(40.)) return;
	HuskAudio->bDropPlayed = true;
	HuskAudio->Bank->At(*this, HuskSound::ECue::Cage, Hit.ImpactPoint, .86f);
}

void ACandleHuskMonster::OnCandelabraHit(UPrimitiveComponent* Part, AActor* Other, UPrimitiveComponent* OtherPart,
	FVector NormalImpulse, const FHitResult& Hit)
{
	if (!HuskAudio || !bCandelabraDropped || HuskAudio->bDropPlayed ||
		Other == this || !Hit.bBlockingHit || Part != DroppedCandelabraMesh.Get()) return;
	HuskAudio->bDropPlayed = true;
	HuskAudio->Bank->At(*this, HuskSound::ECue::Drop, Hit.ImpactPoint, .92f);
}

void ALanternHuskArcaneOrb::PlayOrphanImpact(const FVector& Point)
{
	HuskSound::PlayOrbBreak(*this, Point);
}

void ALanternHuskArcaneOrb::UpdateHuskFlight()
{
	if (IsHidden() || !HuskSound::Local(GetWorld()))
	{
		StopHuskFlight();
		return;
	}
	if (!HuskFlight) HuskFlight = MakeShared<FHuskOrbAudio>();
	if (HuskFlight->bStarted) return;
	if (auto* Sound = HuskSound::Wave(HuskSound::ECue::OrbFlight))
	{
		const AGameStateBase* GS = GetWorld()->GetGameState();
		const double Now = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
		const double Age = FMath::Max(0., Now - HuskLaunchedAt);
		if (Age >= MaxLifetime) return;
		UAudioComponent* V = HuskSound::MakeVoice(*this, 95.f, 1580.f, 0.f);
		HuskFlight->Voice = V;
		HuskFlight->bStarted = true;
		V->SetSound(Sound);
		// Looping SoundWave duration can be indefinite. Master contains 38,400 samples at 48 kHz.
		V->FadeIn(.025f, .76f, float(FMath::Fmod(Age, .80)));
	}
}

void ALanternHuskArcaneOrb::StopHuskFlight()
{
	if (!HuskFlight) return;
	if (auto* V = HuskFlight->Voice.Get()) V->Stop();
	HuskFlight.Reset();
}
