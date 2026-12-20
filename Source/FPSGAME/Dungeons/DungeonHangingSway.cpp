#include "DungeonHangingSway.h"

#include "../FPSWeatherManager.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "TimerManager.h"

namespace DungeonHangingSway
{
	constexpr float WakeDistCm = 3000.f;
	constexpr float FadeStartCm = 2200.f;
	constexpr float NearDistCm = 1600.f;
	constexpr float WeatherTiltShare = 0.38f;   // weather alone never exceeds ~38% of MaxTilt ("light natural sway")
	constexpr float Gravity = 980.f;
	constexpr float Damping = 0.18f;            // heavy iron / brass ring-down
	constexpr float MaxTwistRad = 0.20f;
}

UDungeonHangingSwayComponent::UDungeonHangingSwayComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	SetIsReplicatedByDefault(false);
}

void UDungeonHangingSwayComponent::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		SetComponentTickEnabled(false);
		return;
	}
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(RangeTimer, this, &UDungeonHangingSwayComponent::RefreshRange, 0.5f, true, 0.2f);
	}
}

void UDungeonHangingSwayComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(RangeTimer);
	}
	ResetToRest();
	Parts.Reset();
	Super::EndPlay(Reason);
}

void UDungeonHangingSwayComponent::AddHangingPart(UStaticMeshComponent* Part, float LengthCm, float MaxTiltDeg, float RadiusCm)
{
	if (!IsValid(Part) || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	for (const FPart& Existing : Parts)
	{
		if (Existing.Comp.Get() == Part)
		{
			return;
		}
	}
	FPart P;
	P.Comp = Part;
	P.RestRelRot = Part->GetRelativeRotation().Quaternion();
	P.LengthCm = FMath::Max(LengthCm, 10.f);
	P.RadiusCm = RadiusCm;
	P.MaxTiltRad = FMath::DegreesToRadians(FMath::Clamp(MaxTiltDeg, 2.f, 30.f));
	// Physical pendulum: effective length ~ 2/3 of the hanging length.
	P.Omega = FMath::Sqrt(DungeonHangingSway::Gravity / (0.66f * P.LengthCm));
	P.Phase = float(Parts.Num()) * 1.93f + FMath::Fmod(Part->GetRelativeLocation().Y * 0.013f, 2.f * PI);
	Parts.Add(P);
}

void UDungeonHangingSwayComponent::ClearHangingParts()
{
	ResetToRest();
	Parts.Reset();
	SetComponentTickEnabled(false);
}

void UDungeonHangingSwayComponent::ResetToRest()
{
	if (IsEngineExitRequested())
	{
		return;
	}
	for (FPart& P : Parts)
	{
		P.Pitch = P.PitchVel = P.Roll = P.RollVel = P.Yaw = P.YawVel = 0.f;
		P.TargetPitch = P.TargetRoll = P.TargetYaw = 0.f;
		if (UStaticMeshComponent* C = P.Comp.Get())
		{
			C->SetRelativeRotation(P.RestRelRot);
		}
	}
}

void UDungeonHangingSwayComponent::RefreshRange()
{
	UWorld* World = GetWorld();
	AActor* Owner = GetOwner();
	if (!World || !Owner || Parts.IsEmpty())
	{
		SetComponentTickEnabled(false);
		return;
	}
	bool bAnyVisible = false;
	for (const FPart& P : Parts)
	{
		const UStaticMeshComponent* C = P.Comp.Get();
		if (C && C->IsVisible() && !C->bHiddenInGame)
		{
			bAnyVisible = true;
			break;
		}
	}
	bool bHasView = false;
	const float DistCm = float(VillagePresentationView::BudgetDistance(*World, Owner->GetActorLocation(), 150.0, &bHasView));
	DistanceWeight = 1.f - FMath::SmoothStep(DungeonHangingSway::FadeStartCm, DungeonHangingSway::WakeDistCm, DistCm);
	if (!bAnyVisible || !bHasView || DistanceWeight <= 0.f)
	{
		if (IsComponentTickEnabled())
		{
			ResetToRest();
			SetComponentTickEnabled(false);
		}
		return;
	}
	bNear = DistCm < DungeonHangingSway::NearDistCm;
	SetComponentTickInterval(bNear ? (1.f / 45.f) : (1.f / 15.f));
	if (!IsComponentTickEnabled())
	{
		WindClock = 0.f;
		SetComponentTickEnabled(true);
	}
}

FQuat UDungeonHangingSwayComponent::WorldRestQuat(const FPart& P) const
{
	const UStaticMeshComponent* C = P.Comp.Get();
	const USceneComponent* Parent = C ? C->GetAttachParent() : nullptr;
	return (Parent ? Parent->GetComponentQuat() : FQuat::Identity) * P.RestRelRot;
}

void UDungeonHangingSwayComponent::AddImpulseAtLocation(const FVector& WorldPos, const FVector& WorldDir, float Strength, float RadiusCm)
{
	for (FPart& P : Parts)
	{
		const UStaticMeshComponent* C = P.Comp.Get();
		if (!C)
		{
			continue;
		}
		const FVector Pivot = C->GetComponentLocation();
		const FVector Mid = Pivot - FVector(0.f, 0.f, P.LengthCm * 0.6f);
		const float Dist = FVector::Dist(Mid, WorldPos);
		if (Dist > RadiusCm + P.LengthCm * 0.5f)
		{
			continue;
		}
		const float Falloff = 1.f - FMath::Clamp(Dist / (RadiusCm + P.LengthCm * 0.5f), 0.f, 1.f);
		const FVector Local = WorldRestQuat(P).UnrotateVector(WorldDir.GetSafeNormal2D());
		const float Kick = Strength * Falloff * 2.4f;
		P.PitchVel = FMath::Clamp(P.PitchVel - Local.X * Kick, -3.f, 3.f);
		P.RollVel = FMath::Clamp(P.RollVel + Local.Y * Kick, -3.f, 3.f);
		P.YawVel = FMath::Clamp(P.YawVel + (Local.X - Local.Y) * Kick * 0.35f, -2.f, 2.f);
	}
	if (!Parts.IsEmpty() && !IsComponentTickEnabled() && GetNetMode() != NM_DedicatedServer)
	{
		SetComponentTickEnabled(true);
	}
}

void UDungeonHangingSwayComponent::StepPhysics(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const float T = World->GetTimeSeconds();

	// 1. Weather forcing (refreshed at 10 Hz near / 3.5 Hz mid)
	WindClock -= DeltaTime;
	if (WindClock <= 0.f)
	{
		WindClock = bNear ? 0.10f : 0.28f;
		UFluidPresentationSubsystem* Air = World->GetSubsystem<UFluidPresentationSubsystem>();
		const AFPSWeatherManager* Weather = Air ? Air->WeatherSource() : nullptr;
		const float Rain = Weather ? FMath::Clamp(Weather->GetEffectiveRainIntensity(), 0.f, 1.f) : 0.f;
		const bool bStorm = Weather && Weather->CurrentState == EFPSWeatherState::Storm;
		const float RainBoost = Rain * (bStorm ? 1.6f : 0.9f);
		for (FPart& P : Parts)
		{
			UStaticMeshComponent* C = P.Comp.Get();
			if (!C)
			{
				continue;
			}
			const FVector WindWorld = Air ? Air->WindWithGustAt(C->GetComponentLocation()) : FVector::ZeroVector;
			const FVector WindLocal = WorldRestQuat(P).UnrotateVector(WindWorld);
			const float WindScale = FMath::Clamp(WindWorld.Size2D() / 260.f, 0.f, 1.3f);
			const float G1 = FMath::Sin(T * 1.31f + P.Phase);
			const float G2 = FMath::Sin(T * 2.57f - P.Phase * 0.7f);
			const float G3 = FMath::Sin(T * 4.63f + P.Phase * 1.3f);
			const float Gust = 0.62f * G1 + 0.28f * G2 + 0.10f * G3;
			const float CalmDeg = 0.55f + 0.35f * G1;
			// Tip leans downwind: +X wind -> negative pitch, +Y wind -> positive roll (pivot hangs along -Z).
			const float LoadX = FMath::Clamp(WindLocal.X / 260.f, -1.2f, 1.2f);
			const float LoadY = FMath::Clamp(WindLocal.Y / 260.f, -1.2f, 1.2f);
			const float PitchDeg = CalmDeg * Gust - LoadX * (1.2f + 2.4f * RainBoost) + Gust * (0.8f * WindScale + 2.6f * RainBoost);
			const float RollDeg = CalmDeg * FMath::Sin(T * 1.07f + P.Phase + 1.3f) + LoadY * (1.2f + 2.4f * RainBoost) + G2 * (0.7f * WindScale + 2.3f * RainBoost);
			const float YawDeg = (0.8f + 1.6f * WindScale + 3.0f * RainBoost) * FMath::Sin(T * 0.83f + P.Phase * 1.4f);
			const float Cap = P.MaxTiltRad * DungeonHangingSway::WeatherTiltShare;
			P.TargetPitch = FMath::Clamp(FMath::DegreesToRadians(PitchDeg) * DistanceWeight, -Cap, Cap);
			P.TargetRoll = FMath::Clamp(FMath::DegreesToRadians(RollDeg) * DistanceWeight, -Cap, Cap);
			P.TargetYaw = FMath::Clamp(FMath::DegreesToRadians(YawDeg) * DistanceWeight, -DungeonHangingSway::MaxTwistRad * 0.6f, DungeonHangingSway::MaxTwistRad * 0.6f);
			if (Rain > 0.15f && FMath::Sin(T * 12.9f + P.Phase * 3.1f) * FMath::Sin(T * 19.7f - P.Phase) > 0.84f)
			{
				const float Tap = (0.08f + 0.16f * Rain) * (bStorm ? 1.4f : 1.f);
				P.PitchVel += Tap * FMath::Sign(G2);
				P.RollVel += Tap * 0.8f * FMath::Sign(G3);
			}
		}
	}

	// 2. Pawn collision: capsule brushing the hanging segment pushes it aside (soft penetration constraint + impulse)
	if (bNear)
	{
		for (const APawn* Pawn : TActorRange<APawn>(World))
		{
			if (!IsValid(Pawn))
			{
				continue;
			}
			float CapR = 34.f, CapHH = 90.f;
			if (const ACharacter* Ch = Cast<ACharacter>(Pawn))
			{
				if (const UCapsuleComponent* Cap = Ch->GetCapsuleComponent())
				{
					CapR = Cap->GetScaledCapsuleRadius();
					CapHH = Cap->GetScaledCapsuleHalfHeight();
				}
			}
			const FVector PawnPos = Pawn->GetActorLocation();
			const FVector PawnVel = Pawn->GetVelocity();
			for (FPart& P : Parts)
			{
				UStaticMeshComponent* C = P.Comp.Get();
				if (!C)
				{
					continue;
				}
				const FVector Pivot = C->GetComponentLocation();
				if (FVector::DistSquared2D(Pivot, PawnPos) > FMath::Square(P.LengthCm + CapR + 60.f))
				{
					continue;
				}
				const FQuat Q = C->GetComponentQuat();
				float BestPen = 0.f;
				float BestAlong = 0.f;
				FVector BestDir = FVector::ZeroVector;
				for (int32 k = 1; k <= 4; ++k)
				{
					const float Along = P.LengthCm * (float(k) / 4.f);
					const FVector Pt = Pivot + Q.RotateVector(FVector(0.f, 0.f, -Along));
					if (FMath::Abs(Pt.Z - PawnPos.Z) > CapHH)
					{
						continue;
					}
					const FVector Delta = FVector(Pt.X - PawnPos.X, Pt.Y - PawnPos.Y, 0.f);
					const float Pen = (CapR + P.RadiusCm) - Delta.Size();
					if (Pen > BestPen)
					{
						BestPen = Pen;
						BestAlong = Along;
						BestDir = Delta.GetSafeNormal(UE_SMALL_NUMBER, PawnVel.GetSafeNormal2D());
					}
				}
				if (BestPen <= 0.f)
				{
					continue;
				}
				const FVector Push = (BestDir * 0.7f + PawnVel.GetSafeNormal2D() * 0.3f).GetSafeNormal2D();
				const FVector Local = WorldRestQuat(P).UnrotateVector(Push);
				const float Speed = FMath::Clamp(PawnVel.Size2D() / 300.f, 0.f, 2.f);
				const float Kick = (BestPen / FMath::Max(BestAlong, 10.f)) * 9.f + Speed * 0.9f * DeltaTime * 8.f;
				P.PitchVel = FMath::Clamp(P.PitchVel - Local.X * Kick, -3.f, 3.f);
				P.RollVel = FMath::Clamp(P.RollVel + Local.Y * Kick, -3.f, 3.f);
				P.YawVel = FMath::Clamp(P.YawVel + (Local.X - Local.Y) * Kick * 0.3f, -2.f, 2.f);
			}
		}
	}

	// 3. Substepped damped pendulum integration with a radial cone clamp
	float Remaining = FMath::Min(DeltaTime, 0.12f);
	while (Remaining > UE_SMALL_NUMBER)
	{
		const float H = FMath::Min(Remaining, 1.f / 90.f);
		for (FPart& P : Parts)
		{
			const float W2 = P.Omega * P.Omega;
			const float D = 2.f * DungeonHangingSway::Damping * P.Omega;
			P.PitchVel += (W2 * (FMath::Sin(P.TargetPitch) - FMath::Sin(P.Pitch)) - D * P.PitchVel) * H;
			P.RollVel += (W2 * (FMath::Sin(P.TargetRoll) - FMath::Sin(P.Roll)) - D * P.RollVel) * H;
			P.YawVel += (5.5f * (P.TargetYaw - P.Yaw) - 1.6f * P.YawVel) * H;
			P.Pitch += P.PitchVel * H;
			P.Roll += P.RollVel * H;
			const float Tilt = FMath::Sqrt(P.Pitch * P.Pitch + P.Roll * P.Roll);
			if (Tilt > P.MaxTiltRad)
			{
				const float S = P.MaxTiltRad / Tilt;
				P.Pitch *= S;
				P.Roll *= S;
				P.PitchVel *= 0.45f;
				P.RollVel *= 0.45f;
			}
			P.Yaw = FMath::Clamp(P.Yaw + P.YawVel * H, -DungeonHangingSway::MaxTwistRad, DungeonHangingSway::MaxTwistRad);
		}
		Remaining -= H;
	}

	for (FPart& P : Parts)
	{
		if (UStaticMeshComponent* C = P.Comp.Get())
		{
			const FQuat Sway = FQuat(FVector::ZAxisVector, P.Yaw) * FQuat(FVector::YAxisVector, P.Pitch) * FQuat(FVector::XAxisVector, P.Roll);
			C->SetRelativeRotation(P.RestRelRot * Sway);
		}
	}
}

void UDungeonHangingSwayComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
	Super::TickComponent(DeltaTime, TickType, TickFunction);
	if (Parts.IsEmpty())
	{
		SetComponentTickEnabled(false);
		return;
	}
	StepPhysics(DeltaTime);
}
