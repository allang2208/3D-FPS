#include "BelltailSerpentLord.h"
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
			if (P.Z < 0. || P.Z > 110. || P.SizeSquared2D() > FMath::Square(320.)) return;
			Nodes.Add({float(P.Y),float(-P.X),Radius,float(P.Z)-102.f-Radius,float(P.Z)-102.f+Radius});
		};
		Link(TEXT("abdomen_05"), 37.f);
		Link(TEXT("abdomen_07"), 35.f);
		Link(TEXT("abdomen_09"), 32.f);
		if (IsSlithering() || Motion.Move == EMove::Idle)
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
	if (bApproaching) Speed = bAtEntrance ? 270.f : 390.f;
	else if (bChasing && Target.IsValid())
	{
		const double Range = FVector::Dist2D(GetActorLocation(), MonsterTargeting::ContactBody(Target.Get())->GetActorLocation());
		Speed = FMath::GetMappedRangeValueClamped(FVector2D(350., 550.), FVector2D(420., 565.), Range);
	}
	GetCharacterMovement()->MaxWalkSpeed = Speed;
	if (bWalking == bMoving)
	{
		if (bMoving && bChasing && Motion.Move == EMove::IdleToSlither) Enter(EMove::Slither);
		return;
	}
	bWalking = bMoving;
	// A full 62-frame start hides most short pursuits. Blend directly from
	// the displayed pose into the moving wave when combat already has a target.
	if (bMoving) Enter(bChasing ? EMove::Slither : EMove::IdleToSlither);
	else Enter(EMove::SlitherToIdle);
}

float ABelltailSerpentLord::TravelTime(float Age, float Length, bool bStart)
{
	// One V3 ventral wave per 416 cm, independent of brakes, slows or turns.
	constexpr float Stride = 416.f;
	const FVector Here = GetActorLocation();
	const float Dt = GetWorld()->GetDeltaSeconds();
	const uint16 PhaseTime = uint16(FMath::FloorToInt(Age * 100.f));
	if (HasAuthority())
	{
		const float Delta = float(FVector::Dist2D(Here, LastTravelLocation));
		LastTravelLocation = Here;
		if (bStart) Wave = 0.f;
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
	return Wave * Length;
}

float ABelltailSerpentLord::ClipSeconds(float Age) const
{
	// Presentation and hit windows consume the same monotonic clock.
	auto Recover = [Age](float Frame, float Rate)
	{
		return Age + FMath::Max(0.f, Age - Frame / 60.f) * (Rate - 1.f);
	};
	switch (Motion.Move)
	{
	case EMove::FangBite: return Recover(36.f, 1.36f);
	case EMove::CoilLunge: return Recover(61.f, 1.35f);
	case EMove::TailHammerSweep: return Age * Belltail::SweepRate;
	case EMove::TailGroundSlam: return Recover(166.f, 1.28f);
	case EMove::SlitherToIdle: return Age * 1.65f;
	default: return Age;
	}
}
