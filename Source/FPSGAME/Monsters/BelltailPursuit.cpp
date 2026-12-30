#include "BelltailSerpentLord.h"
#include "BelltailShriek.h"
#include "MonsterTargeting.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

void ABelltailSerpentLord::RegisterBody(bool bInitial)
{
	auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>();
	if (!Contacts || UEntityContactSubsystem::GetContactGovernanceScope() <= 0 || IsMonsterDead()) return;
	// Only replace the generic camera shields on spawn. Updates preserve passthrough leases.
	if (bInitial) Contacts->UnregisterEntity(this);
	ContactProfile.bEnabled = ContactProfile.bHasCameraShield = true;
	ContactProfile.Weight = EEntityContactWeight::Immovable;
	auto& Nodes = ContactProfile.Nodes;
	Nodes.Reset(11);
	Nodes.Add({ 112.f, 0.f, 46.f, -75.f, 104.f });
	Nodes.Add({  60.f, 0.f, 54.f, -95.f, 102.f });
	Nodes.Add({   0.f, 0.f, 58.f,-102.f,  40.f });
	Nodes.Add({ -65.f, 0.f, 51.f,-102.f, -18.f });
	if (!bInitial)
	{
		// Mesh faces +Y, relative yaw -90. Use mesh space so network smoothing
		// cannot translate the exclusion volume independently of the capsule.
		auto Link = [this,&Nodes](FName Bone, float Radius)
		{
			const FVector P = GetMesh()->GetSocketTransform(Bone, RTS_Component).GetLocation();
			const bool Neck = Bone==TEXT("neck_collar") || Bone==TEXT("throat_core");
			if (P.Z < 0. || P.Z > (Neck?180.:110.) || P.SizeSquared2D() > FMath::Square(320.)) return;
			Nodes.Add({float(P.Y),float(-P.X),Radius,float(P.Z)-102.f-Radius,float(P.Z)-102.f+Radius});
		};
		Link(TEXT("abdomen_05"), 37.f);
		Link(TEXT("abdomen_07"), 35.f);
		Link(TEXT("abdomen_09"), 32.f);
		if (IsSlithering() || Motion.Move == EMove::Idle || Motion.Move==EMove::IdleToSlither ||
			Motion.Move==EMove::SlitherToIdle)
		{
			Link(TEXT("tail_01"), 25.f);
			Link(TEXT("tail_04"), 22.f);
		}
		// During strikes the jaw and weapon must reach the player before any push.
		if (IsSlithering())
		{
			Link(TEXT("neck_collar"), 37.f);
			Link(TEXT("throat_core"), 35.f);
		}
	}
	Contacts->RegisterEntity(this, ContactProfile);
}

void ABelltailSerpentLord::SetTravel(bool bMoving, bool bChasing)
{
	float Speed = 205.f;
	if (bChasing && Target.IsValid())
	{
		const double Range = FVector::Dist2D(GetActorLocation(), MonsterTargeting::ContactBody(Target.Get())->GetActorLocation());
		Speed = FMath::GetMappedRangeValueClamped(FVector2D(350., 550.), FVector2D(420., 565.), Range);
	}
	GetCharacterMovement()->MaxWalkSpeed = Speed;
	// A one-tick path refresh is not a request to coil up and uncoil again.
	const double Now = Clock();
	if (!bMoving && bWalking && (Motion.Move == EMove::Slither || Motion.Move==EMove::IdleToSlither))
	{
		if (BrakeAfter < 0.) BrakeAfter = Now + .105;
		if (Now < BrakeAfter) return;
	}
	BrakeAfter = -1.;
	if (bWalking == bMoving) return;
	bWalking = bMoving;
	// All fresh starts use the short V5 weight transfer. Only a stride interrupted
	// by a brief brake should resume in flight. Attacks can interrupt either clip.
	if (bMoving)
	{
		const bool Resume = Motion.Move==EMove::SlitherToIdle && LastWaveAt>=0. && Now-LastWaveAt<.42;
		Enter(Resume ? EMove::Slither : EMove::IdleToSlither);
	}
	else Enter(EMove::SlitherToIdle);
}

UAnimSequence* ABelltailSerpentLord::PursuitLayer(float& Weight) const
{
	if (!IsSlithering() || !bPresented || Motion.Serial!=PresentedSerial || !PursuitClip || GaitMix<=.001f) return nullptr;
	Weight = GaitMix;
	return PursuitClip.Get();
}

float ABelltailSerpentLord::TravelTime(float Age, float Length, bool bStart)
{
	// One ventral wave per 416 cm, independent of brakes, slows or turns.
	constexpr float Stride = 416.f;
	const FVector Here = GetActorLocation();
	const float Dt = GetWorld()->GetDeltaSeconds();
	const float DesiredMix = FMath::SmoothStep(230.f,390.f,float(GetVelocity().Size2D()));
	if (bStart && (LastWaveAt<0. || Motion.Start-LastWaveAt>=.42)) GaitMix=0.f;
	GaitMix = FMath::Lerp(GaitMix,DesiredMix,1.f-FMath::Exp(-10.f*Dt));
	if (FMath::IsNearlyEqual(GaitMix,DesiredMix,.002f)) GaitMix=DesiredMix;
	const uint16 PhaseTime = uint16(FMath::FloorToInt(Age * 100.f));
	if (HasAuthority())
	{
		const float Delta = float(FVector::Dist2D(Here, LastTravelLocation));
		LastTravelLocation = Here;
		if (bStart) Wave = Motion.WavePhase / 256.f;
		else if (Delta <= FMath::Max(140.f, 650.f * Dt) && GetCharacterMovement()->IsMovingOnGround())
			Wave = FMath::Frac(Wave + Delta / Stride);
		if (uint16(PhaseTime - Motion.WaveTick) >= 10)
		{
			Motion.WaveTick = PhaseTime;
			Motion.WavePhase = uint8(Wave * 256.f);
		}
	}
	else
	{
		const float Rate = FMath::Min(float(GetVelocity().Size2D()), 600.f) / Stride;
		const float SinceAnchor = FMath::Clamp(float(int16(PhaseTime - Motion.WaveTick)) * .01f, 0.f, .22f);
		const float Estimate = Motion.WavePhase / 256.f + Rate * SinceAnchor;
		const float Predicted = Wave + Rate * Dt;
		const float Gap = Estimate - Predicted;
		const float Corrected = Predicted + (Gap - FMath::RoundToFloat(Gap)) * FMath::Min(1.f, Dt * 12.f);
		Wave = FMath::Frac(1.f + (bStart ? Estimate : Corrected));
	}
	LastWaveAt = Motion.Start + Age;
	return Wave * Length;
}

float ABelltailSerpentLord::ClipSeconds(float Age) const
{
	// Presentation and hit windows consume the same monotonic clock.
	auto Recover = [Age](float Frame, float Rate)
	{
		// Roll into the authored faster recovery without a step in velocity.
		// Rejoin the original clock after nine frames, with identical end time.
		const float Extra = FMath::Max(0.f, Age - Frame / 60.f);
		const float U = FMath::Min(1.f, Extra / .15f);
		return Age + Extra * U * (2.f - U) * (Rate - 1.f);
	};
	switch (Motion.Move)
	{
	case EMove::FangBite: return Recover(30.f, 1.36f);
	case EMove::CoilLunge: return Recover(54.f, 1.35f);
	case EMove::TailHammerSweep: return Age * Belltail::SweepRate;
	case EMove::SonicShriek: return Age * BelltailShriek::Rate;
	case EMove::TailGroundSlam: return Recover(156.f, 1.28f);
	case EMove::SlitherToIdle: return Age; // V5 braking is already 42 frames.
	default: return Age;
	}
}
