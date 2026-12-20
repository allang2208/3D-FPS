#include "ForestHangingFishSway.h"
#include "FluidPresentationSubsystem.h"
#include "ForestVillageRegion.h"
#include "VillagePresentationView.h"
#include "../FPSWeatherManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/Level.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "TimerManager.h"

namespace
{
    constexpr float kSwayWakeDistCm   = 3800.f;
    constexpr float kSwayFadeStartCm  = 2800.f;
    constexpr float kSwayDetailDistCm = 1800.f;
    constexpr float kBrushRadiusCm    = 160.f;
    constexpr float kBrushHalfHeightCm = 145.f;
    constexpr float kMaxTiltRad       = 0.28f; // ~16.0 deg max radial cone swing (gentle & never clips drying bar!)
    constexpr float kMaxTwistRad      = 0.24f; // ~13.8 deg max torsional rope twist
}

UForestHangingFishSwayComponent::UForestHangingFishSwayComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
}

void UForestHangingFishSwayComponent::BeginPlay()
{
    Super::BeginPlay();
    UWorld* World = GetWorld();
    const bool bDedicated = !World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()
        || (World->GetGameInstance() && World->GetGameInstance()->IsDedicatedServerInstance());
    if (bDedicated)
    {
        SetComponentTickEnabled(false);
        return;
    }
    OwnerRegion = Cast<AForestVillageRegion>(GetOwner());
    World->GetTimerManager().SetTimer(RangeTimer, this, &UForestHangingFishSwayComponent::RefreshBindingsAndRange, 0.75f, true, 0.35f);
}

void UForestHangingFishSwayComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(RangeTimer);
    }
    ResetAllToRest();
    FishStates.Reset();
    Super::EndPlay(Reason);
}

void UForestHangingFishSwayComponent::ResetAllToRest()
{
    if (IsEngineExitRequested()) return;
    for (FHungFishState& S : FishStates)
    {
        S.PitchRad = S.PitchVel = 0.f;
        S.RollRad = S.RollVel = 0.f;
        S.YawTwistRad = S.YawTwistVel = 0.f;
        S.TargetPitchRad = S.TargetRollRad = S.TargetYawRad = 0.f;
        if (S.Comp.IsValid())
        {
            S.Comp->SetRelativeRotation(S.RestRelRot);
        }
    }
}

void UForestHangingFishSwayComponent::DiscoverHungFish(ULevel* CabinLevel)
{
    FishStates.Reset();
    if (!CabinLevel) return;
    int32 Index = 0;
    for (AActor* Act : CabinLevel->Actors)
    {
        if (!IsValid(Act) || !Act->ActorHasTag(TEXT("FishingCamp.Root"))) continue;
        TInlineComponentArray<UStaticMeshComponent*> Comps(Act);
        for (UStaticMeshComponent* Comp : Comps)
        {
            if (!IsValid(Comp) || !Comp->ComponentHasTag(TEXT("FishingCamp.HungFish"))) continue;
            // Ensure mobility & VSM safety (per SmithSignMotion guardrail: swaying props cast no VSM pages!)
            if (Comp->Mobility != EComponentMobility::Movable)
            {
                Comp->SetMobility(EComponentMobility::Movable);
            }
            Comp->SetCastShadow(false);
            Comp->SetVisibleInRayTracing(false);
            Comp->bAffectDistanceFieldLighting = false;
            Comp->SetForcedLodModel(1);

            FHungFishState State;
            State.Comp = Comp;
            State.RestRelRot = Comp->GetRelativeRotation().Quaternion();
            // Distinct natural pendulum frequency & phase per fish so the 7 fish sway organically, never in lockstep!
            const float Hash = FMath::Fmod(float(Index * 1.6180339f + Comp->GetRelativeLocation().X * 0.017f), 1.f);
            State.NaturalOmega = 4.15f + 0.78f * FMath::Abs(Hash);
            State.PhaseOffset = float(Index) * 1.13f + Hash * 2.f * PI;
            FishStates.Add(State);
            ++Index;
        }
    }
}

void UForestHangingFishSwayComponent::RefreshBindingsAndRange()
{
    UWorld* World = GetWorld();
    AForestVillageRegion* Region = OwnerRegion.Get();
    if (!World || !Region)
    {
        SetComponentTickEnabled(false);
        return;
    }

    ULevel* CabinLevel = Region->GetVisibleFishingCabinLevel();
    if (!CabinLevel || !Region->IsFishingCabinRestored())
    {
        if (!FishStates.IsEmpty())
        {
            if (CabinLevel) ResetAllToRest();
            FishStates.Reset();
        }
        SetComponentTickEnabled(false);
        return;
    }

    // Re-bind cleanly if sublevel just streamed in or any weak component expired.
    bool bNeedsDiscover = FishStates.IsEmpty();
    if (!bNeedsDiscover)
    {
        for (const FHungFishState& S : FishStates)
        {
            if (!S.Comp.IsValid()) { bNeedsDiscover = true; break; }
        }
    }
    if (bNeedsDiscover)
    {
        DiscoverHungFish(CabinLevel);
        if (FishStates.IsEmpty())
        {
            SetComponentTickEnabled(false);
            return;
        }
    }

    // Check whether hanging fish are visible (Restored state active, not _Wild hidden).
    bool bAnyVisible = false;
    FVector RackRefPos = Region->FishingCabinOrigin;
    for (const FHungFishState& S : FishStates)
    {
        if (UStaticMeshComponent* C = S.Comp.Get())
        {
            if (C->IsVisible() && !C->bHiddenInGame && C->GetOwner() && !C->GetOwner()->IsHidden())
            {
                bAnyVisible = true;
                RackRefPos = C->GetComponentLocation();
                break;
            }
        }
    }

    bool bHasView = false;
    const float DistCm = VillagePresentationView::Distance(*World, RackRefPos, 0.0, &bHasView);
    DistanceWeight = 1.f - FMath::SmoothStep(kSwayFadeStartCm, kSwayWakeDistCm, DistCm);

    if (!bAnyVisible || !bHasView || DistanceWeight <= 0.f)
    {
        if (IsComponentTickEnabled())
        {
            ResetAllToRest();
            SetComponentTickEnabled(false);
        }
        return;
    }

    bNearDetail = (DistCm < kSwayDetailDistCm);
    SetComponentTickInterval(bNearDetail ? (1.f / 45.f) : (1.f / 12.f));
    if (!IsComponentTickEnabled())
    {
        WindSampleClock = 0.f;
        SetComponentTickEnabled(true);
    }
}

void UForestHangingFishSwayComponent::ApplyPose(FHungFishState& State) const
{
    UStaticMeshComponent* Comp = State.Comp.Get();
    if (!Comp) return;
    // Pivot (0,0,0) is locked strictly inside the forged S-hook eye saddle!
    // Apply Pitch (about local Y), Roll (about local X), and torsional rope Yaw (about local Z) around RestRelRot.
    const FQuat SwayLocal =
        FQuat(FVector::ZAxisVector, State.YawTwistRad) *
        FQuat(FVector::YAxisVector, State.PitchRad) *
        FQuat(FVector::XAxisVector, State.RollRad);
    Comp->SetRelativeRotation(State.RestRelRot * SwayLocal);
}

void UForestHangingFishSwayComponent::StepPhysics(
    float DeltaTime,
    float SimRainOverride,
    bool bUseOverride,
    const FVector& SyntheticBrushPos,
    const FVector& SyntheticBrushVel,
    bool bUseSyntheticBrush)
{
    UWorld* World = GetWorld();
    if (!World || FishStates.IsEmpty()) return;

    const float TimeSec = World->GetTimeSeconds();
    WindSampleClock -= DeltaTime;
    const bool bRefreshWind = (WindSampleClock <= 0.f);
    if (bRefreshWind)
    {
        WindSampleClock = bNearDetail ? 0.10f : 0.28f;
    }

    UFluidPresentationSubsystem* Air = World->GetSubsystem<UFluidPresentationSubsystem>();
    const AFPSWeatherManager* Weather = Air ? Air->WeatherSource() : nullptr;
    const float Rain = bUseOverride
        ? FMath::Clamp(SimRainOverride, 0.f, 1.f)
        : (Weather ? FMath::Clamp(Weather->GetEffectiveRainIntensity(), 0.f, 1.f) : 0.f);
    const bool bStorm = bUseOverride
        ? (SimRainOverride > 0.72f)
        : (Weather && Weather->CurrentState == EFPSWeatherState::Storm);

    // 1. Update Wind / Rain Target Lean & Gust Forcing
    if (bRefreshWind)
    {
        for (int32 i = 0; i < FishStates.Num(); ++i)
        {
            FHungFishState& S = FishStates[i];
            UStaticMeshComponent* Comp = S.Comp.Get();
            if (!Comp) continue;

            const FVector WorldPos = Comp->GetComponentLocation();
            const FVector WindWorld = bUseOverride
                ? FVector(165.f + 220.f * Rain, 85.f + 110.f * Rain, 0.f)
                : (Air ? Air->WindWithGustAt(WorldPos) : FVector::ZeroVector);

            // Convert world wind into the fish's rest local frame so Pitch/Roll lean physically DOWNWIND!
            const FTransform ParentXform = Comp->GetAttachParent() ? Comp->GetAttachParent()->GetComponentTransform() : FTransform::Identity;
            const FQuat WorldRestQuat = ParentXform.GetRotation() * S.RestRelRot;
            const FVector WindLocal = WorldRestQuat.UnrotateVector(WindWorld);

            const float Gust1 = FMath::Sin(TimeSec * 1.47f + S.PhaseOffset);
            const float Gust2 = FMath::Sin(TimeSec * 2.83f - S.PhaseOffset * 0.71f);
            const float Gust3 = FMath::Sin(TimeSec * 4.91f + S.PhaseOffset * 1.37f);
            const float GustMix = 0.62f * Gust1 + 0.28f * Gust2 + 0.10f * Gust3;

            // Gentle perpetual lakeside air breathing (~1.2..2.2 deg), ramping subtly in wind/rain/storm (~6..11 deg)
            const float WindScale = FMath::Clamp(WindWorld.Size2D() / 240.f, 0.f, 1.4f);
            const float RainBoost = Rain * (bStorm ? 1.55f : 0.95f);
            const float CalmBreezeDeg = 1.4f + 0.7f * Gust1;

            // Downwind projection onto fish local X (drives Pitch) & local Y (drives Roll)
            const float LocalLoadX = FMath::Clamp(WindLocal.X / 240.f, -1.25f, 1.25f);
            const float LocalLoadY = FMath::Clamp(WindLocal.Y / 240.f, -1.25f, 1.25f);

            const float PitchDeg =
                (CalmBreezeDeg * 0.70f * GustMix) +
                LocalLoadX * (2.2f + 2.6f * RainBoost) +
                GustMix * (1.2f * WindScale + 2.8f * RainBoost);

            const float RollDeg =
                (CalmBreezeDeg * 0.80f * FMath::Sin(TimeSec * 1.29f + S.PhaseOffset + 1.1f)) -
                LocalLoadY * (2.4f + 2.8f * RainBoost) +
                Gust2 * (1.1f * WindScale + 2.5f * RainBoost);

            const float YawDeg =
                (1.8f + 2.8f * WindScale + 4.2f * RainBoost) * FMath::Sin(TimeSec * 0.92f + S.PhaseOffset * 1.4f) +
                (1.0f + 1.8f * RainBoost) * Gust3;

            const float W = bUseOverride ? 1.f : DistanceWeight;
            S.TargetPitchRad = FMath::Clamp(FMath::DegreesToRadians(PitchDeg) * W, -kMaxTiltRad * 0.72f, kMaxTiltRad * 0.72f);
            S.TargetRollRad  = FMath::Clamp(FMath::DegreesToRadians(RollDeg) * W,  -kMaxTiltRad * 0.72f, kMaxTiltRad * 0.72f);
            S.TargetYawRad   = FMath::Clamp(FMath::DegreesToRadians(YawDeg) * W,   -kMaxTwistRad * 0.75f, kMaxTwistRad * 0.75f);

            // Stochastic raindrop micro-tremor impulses when raining!
            if (Rain > 0.12f)
            {
                const float DropPulse = FMath::Sin(TimeSec * 13.7f + S.PhaseOffset * 3.1f) * FMath::Sin(TimeSec * 21.3f - S.PhaseOffset);
                if (DropPulse > 0.82f)
                {
                    const float Tap = (0.16f + 0.26f * Rain) * (bStorm ? 1.35f : 1.0f);
                    S.PitchVel += Tap * FMath::Sign(Gust2);
                    S.RollVel  += Tap * 0.85f * FMath::Sign(Gust3);
                }
            }
        }
    }

    // 2. Player & NPC Proximity Wake / Brush Impulse Injection
    auto InjectWakeFromMover = [&](const FVector& MoverPos, const FVector& MoverVel)
    {
        const float Speed2D = MoverVel.Size2D();
        for (FHungFishState& S : FishStates)
        {
            UStaticMeshComponent* Comp = S.Comp.Get();
            if (!Comp) continue;
            // Hanging fish center of mass sits ~32 cm below its S-hook pivot (0,0,0)
            const FVector FishMid = Comp->GetComponentLocation() + FVector(0.f, 0.f, -32.f);
            const FVector Delta = FishMid - MoverPos;
            if (FMath::Abs(Delta.Z) > kBrushHalfHeightCm) continue;
            const float Dist2D = Delta.Size2D();
            if (Dist2D > kBrushRadiusCm) continue;

            const float Proximity = 1.f - (Dist2D / kBrushRadiusCm);
            const float SpeedFactor = FMath::Clamp(Speed2D / 260.f, 0.f, 2.2f);
            // Direct body-brush (< 72 cm) gives a crisp shove even at slow walk; outer wake (72..160 cm) scales w/ speed!
            const float Strength = (Dist2D < 72.f)
                ? (Proximity * (1.25f + 2.4f * SpeedFactor))
                : (Proximity * Proximity * 1.95f * SpeedFactor);
            if (Strength <= 0.04f) continue;

            // Combine radial outward push + aerodynamic slipstream velocity along mover heading
            FVector PushDir = Delta.GetSafeNormal2D();
            if (Speed2D > 15.f)
            {
                PushDir = (PushDir * 0.55f + MoverVel.GetSafeNormal2D() * 0.45f).GetSafeNormal2D();
            }

            const FTransform ParentXform = Comp->GetAttachParent() ? Comp->GetAttachParent()->GetComponentTransform() : FTransform::Identity;
            const FQuat WorldRestQuat = ParentXform.GetRotation() * S.RestRelRot;
            const FVector PushLocal = WorldRestQuat.UnrotateVector(PushDir);

            const float ImpulseScale = Strength * DeltaTime * 5.2f;
            S.PitchVel    = FMath::Clamp(S.PitchVel + PushLocal.X * ImpulseScale, -2.8f, 2.8f);
            S.RollVel     = FMath::Clamp(S.RollVel  - PushLocal.Y * ImpulseScale, -2.8f, 2.8f);
            S.YawTwistVel = FMath::Clamp(S.YawTwistVel + (PushLocal.X * 0.6f + PushLocal.Y * 0.4f) * ImpulseScale * 1.05f, -2.6f, 2.6f);
        }
    };

    if (bUseSyntheticBrush)
    {
        InjectWakeFromMover(SyntheticBrushPos, SyntheticBrushVel);
    }
    else if (bNearDetail)
    {
        for (const APawn* P : TActorRange<APawn>(World))
        {
            if (!IsValid(P)) continue;
            InjectWakeFromMover(P->GetActorLocation(), P->GetVelocity());
        }
    }

    // 3. Bounded Substepped 2-DOF Damped Harmonic Pendulum + Torsional Twist Integration
    float Remaining = FMath::Min(DeltaTime, 0.12f);
    while (Remaining > SMALL_NUMBER)
    {
        const float h = FMath::Min(Remaining, 1.f / 90.f);
        for (FHungFishState& S : FishStates)
        {
            const float OmegaSq = S.NaturalOmega * S.NaturalOmega; // ~17.2..24.3 rad^2/s^2
            const float Damp = 2.f * 0.22f * S.NaturalOmega;       // Weighted salted trout ring-down (zeta = 0.22)

            const float AccPitch = OmegaSq * (FMath::Sin(S.TargetPitchRad) - FMath::Sin(S.PitchRad)) - Damp * S.PitchVel;
            const float AccRoll  = OmegaSq * (FMath::Sin(S.TargetRollRad)  - FMath::Sin(S.RollRad))  - Damp * S.RollVel;
            // Hemp rope torsional restoring stiffness is softer than gravity pendulum -> gentle lazy spin!
            const float AccYaw   = 6.8f * (S.TargetYawRad - S.YawTwistRad) - 1.55f * S.YawTwistVel;

            S.PitchVel    += AccPitch * h;
            S.RollVel     += AccRoll * h;
            S.YawTwistVel += AccYaw * h;

            S.PitchRad += S.PitchVel * h;
            S.RollRad  += S.RollVel * h;
            // Radial 2D cone clamp so combined diagonal tilt NEVER exceeds kMaxTiltRad (~16 deg)!
            const float TiltMag = FMath::Sqrt(S.PitchRad * S.PitchRad + S.RollRad * S.RollRad);
            if (TiltMag > kMaxTiltRad)
            {
                const float ClampScale = kMaxTiltRad / TiltMag;
                S.PitchRad *= ClampScale;
                S.RollRad  *= ClampScale;
                S.PitchVel *= 0.55f;
                S.RollVel  *= 0.55f;
            }
            S.YawTwistRad = FMath::Clamp(S.YawTwistRad + S.YawTwistVel * h, -kMaxTwistRad, kMaxTwistRad);
        }
        Remaining -= h;
    }

    for (FHungFishState& S : FishStates)
    {
        ApplyPose(S);
    }
}

void UForestHangingFishSwayComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaTime, TickType, TickFunction);
    if (FishStates.IsEmpty())
    {
        SetComponentTickEnabled(false);
        return;
    }
    StepPhysics(DeltaTime, 0.f, false, FVector::ZeroVector, FVector::ZeroVector, false);
}

int32 UForestHangingFishSwayComponent::RunDeterministicSwayAudit(
    float SimRainIntensity,
    float SimulatedPlayerSpeedCmS,
    float SimSeconds,
    float& OutMaxDeflectionDeg)
{
    OutMaxDeflectionDeg = 0.f;
    UWorld* World = GetWorld();
    if (!World) return 0;

    // Discover hung fish directly across all loaded levels (works in headless Stage QA!)
    FishStates.Reset();
    for (ULevel* Lvl : World->GetLevels())
    {
        if (!Lvl) continue;
        TArray<FHungFishState> Prev = MoveTemp(FishStates);
        DiscoverHungFish(Lvl);
        if (FishStates.IsEmpty())
        {
            FishStates = MoveTemp(Prev);
        }
        else
        {
            break;
        }
    }
    if (FishStates.IsEmpty()) return 0;

    DistanceWeight = 1.f;
    bNearDetail = true;
    WindSampleClock = 0.f;

    const FVector FirstFishPos = FishStates[0].Comp.IsValid()
        ? FishStates[0].Comp->GetComponentLocation() + FVector(0.f, 0.f, -32.f)
        : FVector::ZeroVector;
    const FVector BrushPos = FirstFishPos + FVector(55.f, 18.f, 0.f);
    const FVector BrushVel = FVector(SimulatedPlayerSpeedCmS, 0.f, 0.f);

    const float Dt = 1.f / 60.f;
    const int32 Steps = FMath::Clamp(FMath::RoundToInt(SimSeconds / Dt), 1, 300);
    for (int32 s = 0; s < Steps; ++s)
    {
        const bool bBrushActive = (SimulatedPlayerSpeedCmS > 1.f && s < 15);
        StepPhysics(Dt, SimRainIntensity, true, BrushPos, BrushVel, bBrushActive);
        for (const FHungFishState& S : FishStates)
        {
            const float TiltDeg = FMath::RadiansToDegrees(FMath::Sqrt(S.PitchRad * S.PitchRad + S.RollRad * S.RollRad));
            OutMaxDeflectionDeg = FMath::Max(OutMaxDeflectionDeg, TiltDeg);
        }
    }
    return FishStates.Num();
}

int32 AForestVillageRegion::RunHangingFishSwayPreview(float SimRainIntensity, float SimulatedPlayerSpeedCmS, float SimSeconds, float& OutMaxDeflectionDeg)
{
    auto* Sway = FindComponentByClass<UForestHangingFishSwayComponent>();
    if (!Sway)
    {
        Sway = NewObject<UForestHangingFishSwayComponent>(this, TEXT("ForestHangingFishSwayQA"), RF_Transient);
        Sway->RegisterComponent();
    }
    return Sway->RunDeterministicSwayAudit(SimRainIntensity, SimulatedPlayerSpeedCmS, SimSeconds, OutMaxDeflectionDeg);
}
