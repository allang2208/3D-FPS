#include "../FPSGAMECharacter.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Weapons/RuneSwordComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"

void AFPSGAMECharacter::ApplyNetSlideFlag(bool bSliding, bool bFullEntry)
{
    if (bSliding == bIsSliding) return;
    if (bSliding)
    {
        if (bFullEntry) { StartSlide(); return; }
        bIsSliding = true;
        bSlideDownhill = false;
        SlideAge = 0.0f;
        SlideTimeRemaining = SlideMaximumTime;
        UCharacterMovementComponent* Movement = GetCharacterMovement();
        Movement->GroundFriction = 0.0f;
        Movement->BrakingDecelerationWalking = 0.0f;
    }
    else
    {
        StopSlide(false);
    }
}

float AFPSGAMECharacter::EffectiveSlideMaxSpeed() const
{
    const auto* Status = FindComponentByClass<UCombatStatusFormula>();
    const float StatusMultiplier = Status ? Status->MovementMultiplier() : 1.f;
    const float GaleScale = RuneSword ? RuneSword->GaleMoveScale() : 1.f;
    const float EffectiveSprint = SprintSpeed * StatusMultiplier * GaleScale;
    const float DefaultSprint = GetClass()->GetDefaultObject<AFPSGAMECharacter>()->SprintSpeed;
    // Allow slow debuffs / heavy weapons to reduce the cap proportionally,
    // while strictly enforcing SlideMaxSpeed as an absolute ceiling against buff/slope stacking.
    const float SlowScale = FMath::Clamp(EffectiveSprint / FMath::Max(1.f, DefaultSprint), 0.35f, 1.f);
    const float ScaledCeiling = SlideMaxSpeed * SlowScale;
    return FMath::Max(CrouchSpeed + 1.f, FMath::Min(ScaledCeiling, SlideMaxSpeed));
}

void AFPSGAMECharacter::UpdateSlide(float DeltaSeconds)
{
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    const float PreviousSlideAge = SlideAge;
    SlideAge += DeltaSeconds;
    FVector HorizontalVelocity(Movement->Velocity.X, Movement->Velocity.Y, 0.f);
    const float Speed = HorizontalVelocity.Size();
    // Check actual collision-constrained speed before applying downhill sustain:
    // a wall, disabled movement or a higher-priority action must still end it.
    if (Speed <= CrouchSpeed || IsTraversing() || IsDodging() || IsMeleeSkillMovementLocked()
        || (Controller && Controller->IsMoveInputIgnored())
        || (!Movement->IsMovingOnGround() && !Movement->IsFalling()))
    {
        StopSlide(false);
        return;
    }

    const UCapsuleComponent* Capsule = GetCapsuleComponent();
    const FVector Direction = HorizontalVelocity / Speed;
    const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, Capsule->GetScaledCapsuleHalfHeight());
    FCollisionQueryParams Params(SCENE_QUERY_STAT(SlideDownhill), false, this);
    const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
    const auto TraceFloor = [&](const FVector& Position, float Up, float Down, FHitResult& Hit)
    {
        return GetWorld()->LineTraceSingleByChannel(Hit, Position + FVector(0.f, 0.f, Up),
            Position - FVector(0.f, 0.f, Down), Capsule->GetCollisionObjectType(), Params, Responses)
            && Movement->IsWalkable(Hit);
    };

    FHitResult FloorHit;
    if (Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor())
    {
        FloorHit = Movement->CurrentFloor.HitResult;
    }
    else if (!(bSlideDownhill && Movement->IsFalling() && Movement->Velocity.Z <= 0.f
        && TraceFloor(Feet, 4.f, Movement->MaxStepHeight + 4.f, FloorHit)))
    {
        // Only an already-descending slide can bridge a normal-height stair
        // drop. Jumps call StopSlide before launch; open ledges end the slide.
        StopSlide(false);
        return;
    }

    // Slope thresholds with enter/maintain hysteresis (default 12 deg enter / 9 deg maintain):
    // ignores random dungeon heightmap ripples and gentle <=10 deg cavern tunnels while
    // preserving uninterrupted flow on real long downhill hills, ramps, and staircases.
    const float EnterAngleDeg = FMath::Clamp(SlideDownhillEnterAngleDeg, 1.f, 44.f);
    const float MaintainAngleDeg = FMath::Clamp(SlideDownhillMaintainAngleDeg, 1.f, EnterAngleDeg);
    const float ActiveAngleDeg = bSlideDownhill ? MaintainAngleDeg : EnterAngleDeg;
    const float ActiveGradeThreshold = FMath::Tan(FMath::DegreesToRadians(ActiveAngleDeg));

    // A surface is downhill only along travel, not merely because it is tilted.
    const float UnderfootGrade = FVector::DotProduct(Direction, FloorHit.ImpactNormal)
        / FMath::Max(.01f, float(FloorHit.ImpactNormal.Z));

    // Two-point macro look-ahead (~0.55m and ~1.15m ahead): distinguishes genuine sustained
    // downhills and multi-step staircases from 15cm dungeon heightmap rock ripples or single curbs.
    const float FarProbeDist = FMath::Clamp(Speed * .13f, 95.f, 145.f);
    const float MidProbeDist = FarProbeDist * .5f;
    const float WalkableZ = FMath::Max(.1f, Movement->GetWalkableFloorZ());
    const float MaxWalkableGrade = FMath::Sqrt(FMath::Max(0.f, 1.f - WalkableZ * WalkableZ)) / WalkableZ;
    const auto TraceAhead = [&](float Dist, FHitResult& OutHit)
    {
        const float ProbeDepth = Movement->MaxStepHeight + Dist * MaxWalkableGrade + 16.f;
        const FVector ProbeOrigin(Feet.X + Direction.X * Dist, Feet.Y + Direction.Y * Dist, FloorHit.ImpactPoint.Z);
        return TraceFloor(ProbeOrigin, Movement->MaxStepHeight + 8.f, ProbeDepth, OutHit);
    };

    FHitResult MidHit, FarHit;
    const bool bHasMid = TraceAhead(MidProbeDist, MidHit);
    const bool bHasFar = TraceAhead(FarProbeDist, FarHit);
    const float MidDrop = bHasMid ? (FloorHit.ImpactPoint.Z - MidHit.ImpactPoint.Z) : 0.f;
    const float FarDrop = bHasFar ? (FloorHit.ImpactPoint.Z - FarHit.ImpactPoint.Z) : 0.f;
    const float MidGrade = bHasMid ? (MidDrop / MidProbeDist) : 0.f;
    const float FarGrade = bHasFar ? (FarDrop / FarProbeDist) : 0.f;

    bool bDownhill = false;
    float EffectiveGrade = 0.f;

    // 1) Continuous sloped surface: underfoot slope must exceed threshold AND macro floor ahead
    //    must confirm genuine descent (rejects brief local heightmap bumps on flat dungeon floors).
    if (UnderfootGrade >= ActiveGradeThreshold)
    {
        const float MacroConfirmGrade = ActiveGradeThreshold * .70f;
        const bool bMacroConfirmed = bHasFar
            ? (FarGrade >= MacroConfirmGrade)
            : (bHasMid && MidGrade >= MacroConfirmGrade);
        if (bMacroConfirmed)
        {
            bDownhill = true;
            EffectiveGrade = bHasFar ? FMath::Min(UnderfootGrade, FMath::Max(FarGrade, ActiveGradeThreshold)) : UnderfootGrade;
        }
    }

    // 2) Staircases / stepped ramps: individual treads are flat, so require monotonic descent
    //    across BOTH mid and far probes (filters single curbs and stone relief steps).
    if (!bDownhill && UnderfootGrade >= -ActiveGradeThreshold && bHasMid && bHasFar)
    {
        if (FarGrade >= ActiveGradeThreshold && FarDrop >= 14.f && MidDrop >= 5.f && (FarDrop - MidDrop) >= 6.f)
        {
            bDownhill = true;
            EffectiveGrade = FarGrade;
        }
    }

    const float MaxSlideSpeed = EffectiveSlideMaxSpeed();
    bSlideDownhill = bDownhill;
    if (bDownhill)
    {
        const auto* Status = FindComponentByClass<UCombatStatusFormula>();
        const float StatusMultiplier = Status ? Status->MovementMultiplier() : 1.f;
        const float GaleScale = RuneSword ? RuneSword->GaleMoveScale() : 1.f;
        const float EffectiveSprint = SprintSpeed * StatusMultiplier * GaleScale;
        const float DefaultSprint = GetClass()->GetDefaultObject<AFPSGAMECharacter>()->SprintSpeed;
        // Let speed buffs slightly boost moderate-slope glide while NEVER breaking MaxSlideSpeed.
        const float MoveScale = FMath::Clamp(EffectiveSprint / FMath::Max(1.f, DefaultSprint), 0.35f, 1.15f);

        const float SlopeAngleDeg = FMath::RadiansToDegrees(FMath::Atan(FMath::Clamp(EffectiveGrade, 0.f, 1.5f)));
        const float FullSpeedAngleDeg = FMath::Max(EnterAngleDeg + 2.f, SlideDownhillFullSpeedAngleDeg);
        const float SlopeAlpha = FMath::Clamp((SlopeAngleDeg - EnterAngleDeg) / (FullSpeedAngleDeg - EnterAngleDeg), 0.f, 1.f);
        const float MinCruise = FMath::Min(SlideDownhillMinSpeed, SlideMaxSpeed);
        const float RawTarget = FMath::Lerp(MinCruise, SlideMaxSpeed, SlopeAlpha) * MoveScale;
        const float TargetSpeed = FMath::Clamp(RawTarget, CrouchSpeed + 1.f, MaxSlideSpeed);

        const float ClampedGrade = FMath::Clamp(EffectiveGrade, 0.f, 1.5f);
        const float SinSlope = ClampedGrade / FMath::Sqrt(1.f + ClampedGrade * ClampedGrade);
        float NewSpeed = FMath::Min(Speed, MaxSlideSpeed);
        if (NewSpeed < TargetSpeed)
        {
            // Smooth slope-gravity acceleration toward the slope's equilibrium speed (no instant snap).
            const float SlopeAccel = FMath::Max(320.f, 1600.f * SinSlope);
            NewSpeed = FMath::Min(TargetSpeed, NewSpeed + SlopeAccel * DeltaSeconds);
        }
        else if (NewSpeed > TargetSpeed)
        {
            // Entering a gentle downhill from a fast sprint burst settles smoothly without jolting.
            NewSpeed = FMath::FInterpTo(NewSpeed, TargetSpeed, DeltaSeconds, 2.2f);
        }

        HorizontalVelocity = Direction * FMath::Min(NewSpeed, MaxSlideSpeed);
        // Sustain indefinitely while truly sliding downhill, with a natural ~1.15s flat runoff at the bottom
        // (1100 * exp(-1.5 * 1.15) ≈ 196 cm/s, letting friction finish smoothly without a full 2.0s reset exploit).
        constexpr float DownhillFlatRunoffSeconds = 1.15f;
        SlideTimeRemaining = FMath::Max(SlideTimeRemaining, FMath::Min(SlideMaximumTime, DownhillFlatRunoffSeconds));
    }
    else
    {
        // Flat ground or sub-threshold slopes: normal friction decay, no free downhill acceleration,
        // and natural uphill gravity braking when sliding into an incline.
        SlideTimeRemaining -= DeltaSeconds;
        float NewSpeed = FMath::Min(Speed, MaxSlideSpeed) * FMath::Exp(-SlideFriction * DeltaSeconds);
        if (UnderfootGrade < -0.05f)
        {
            const float UphillGrade = FMath::Clamp(-UnderfootGrade, 0.f, 1.5f);
            const float SinUphill = UphillGrade / FMath::Sqrt(1.f + UphillGrade * UphillGrade);
            NewSpeed = FMath::Max(0.f, NewSpeed - (980.f * SinUphill) * DeltaSeconds);
        }
        HorizontalVelocity = Direction * FMath::Min(NewSpeed, MaxSlideSpeed);
    }
    Movement->Velocity.X = HorizontalVelocity.X;
    Movement->Velocity.Y = HorizontalVelocity.Y;
    // Resolve the elapsed slide time before this frame's decay can end it.
    // Otherwise a threshold crossing on the last slide frame is silently lost.
    // StartSlide resets the age; sustained downhill slides still trigger once.
    constexpr float CowboyReloadDelay = .25f;
    if (PreviousSlideAge < CowboyReloadDelay && SlideAge >= CowboyReloadDelay) TryCowboyReload();
    if (SlideTimeRemaining <= 0.f || HorizontalSpeed() <= CrouchSpeed) StopSlide(false);
}
