#include "TownEnergyMotion.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInterface.h"

namespace
{
    // AmberR4 geometric datums in local crystal/pedestal space (cm; Z=0 is ground, Z=47 is stone plinth top).
    const FVector CrystalPivot(0., 0., 386.3);
    constexpr double StoneTopZ = 47.0;
    constexpr double StoneOuterRadius = 274.0;
    constexpr double LinkHalfRadius = 3.5;

    // Collapsed pose rests cleanly between the +45 deg and -45 deg floor anchors, flat hex face on the stone plinth.
    constexpr double FallYawDeg = 10.0;
    constexpr double FallTiltDeg = 90.5;
    constexpr double FallAxialRollDeg = 30.0;
    const FVector FallCenterOffset(26.0, 4.5, -264.5); // Center Z = 386.3 - 264.5 = 121.8 -> flat facet Z = 46.45 cm

    constexpr double CollapseDuration = 1.35;
    constexpr double RestoreDuration = 3.20;

    double SmoothQuintic(double T)
    {
        T = FMath::Clamp(T, 0., 1.);
        return T * T * T * (T * (T * 6. - 15.) + 10.);
    }

    double PedestalFloorZ(double X, double Y)
    {
        const double R = FMath::Sqrt(X * X + Y * Y);
        const double Edge = FMath::Clamp((R - (StoneOuterRadius - 8.)) / 16., 0., 1.);
        const double GroundZ = FMath::Lerp(StoneTopZ, 1.0, Edge * Edge * (3. - 2. * Edge));
        return GroundZ + LinkHalfRadius;
    }

    void ComputeFallAxes(FVector& OutTiltAxis)
    {
        const double YawRad = FMath::DegreesToRadians(FallYawDeg);
        OutTiltAxis = FVector(-FMath::Sin(YawRad), FMath::Cos(YawRad), 0.);
    }
}

UTownEnergyMotion::UTownEnergyMotion()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
    SetIsReplicatedByDefault(false);
}

void UTownEnergyMotion::Assemble(UStaticMeshComponent* Display, UStaticMesh* SingleLink)
{
    if (!Display || !SingleLink) return;
    Quartz = Display;
    Rest = Quartz->GetRelativeLocation();
    auto* Parent = GetOwner();
    Iron = NewObject<UInstancedStaticMeshComponent>(Parent, TEXT("SuspensionLinks"));
    Parent->AddInstanceComponent(Iron);
    Iron->SetupAttachment(Parent->GetRootComponent());
    Iron->SetRelativeLocation(Rest);
    Iron->SetMobility(EComponentMobility::Movable);
    Iron->SetStaticMesh(SingleLink);
    Iron->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Iron->SetGenerateOverlapEvents(false);
    Iron->SetCanEverAffectNavigation(false);
    Iron->SetCastShadow(false);
    Iron->SetReceivesDecals(false);
    Iron->SetVisibleInRayTracing(false);
    Iron->SetAffectDistanceFieldLighting(false);
    Iron->bAffectDynamicIndirectLighting = false;
    Iron->SetCullDistances(12000, 14500);
    Iron->ComponentTags.AddUnique(TEXT("TownEnergy.NoFocus"));
    Instances.SetNum(Runs * Links);
    // Same shoe, pin and pivot datums as restraints.py. Reflect Blender Y at
    // import. Pin the points through the eyes, not at the ends of the plates.
    for (int32 I = 0; I < Runs; ++I)
    {
        const double Theta = UE_DOUBLE_PI * (.25 + .5 * I);
        auto Unit = [](double A) { return FVector(FMath::Cos(A), -FMath::Sin(A), 0.); };
        const FVector R = Unit(Theta);
        const FVector N = Unit(Theta + ((I % 2) ? 1. : -1.) * UE_DOUBLE_PI / 12.);
        FChain& Chain = Chains[I];
        Chain.Across = FVector::CrossProduct(FVector::UpVector, R);
        const FVector Eye = R * (.58 * FMath::Cos(UE_DOUBLE_PI / 6.) / FMath::Cos(UE_DOUBLE_PI / 12.) + .054)
                          + N * .070 + FVector(0., 0., 2.582);
        const FVector Lean = FVector(0., 0., .822) - R * .57;
        const FVector Pin = R * (1.644 * .9) + FVector(0., 0., .448);
        const FVector Foot = Pin + Lean.GetSafeNormal() * .069;
        Chain.Upper = Eye * 150. - FVector(0., 0., 1.);
        Chain.Lower = Foot * 150. - FVector(0., 0., 1.);
        Chain.Pitch = ((Chain.Upper - Chain.Lower).Size() + 10.5) / Links;
        for (int32 J = 0; J <= Links; ++J)
        {
            const double A = double(J) / Links;
            const FVector V = FMath::Lerp(Chain.Upper, Chain.Lower, A)
                - (R * 35. + FVector(0, 0, 17)) * FMath::Sin(UE_DOUBLE_PI * A);
            Chain.P[J] = Chain.Previous[J] = V;
        }
    }
    for (int32 J = 0; J < 60; ++J) Integrate(1. / 60.);
    Pose();
    Iron->AddInstances(Instances, false, false, false);
    Iron->RegisterComponent();
    if (auto* State = GetWorld()->GetGameState()) Clock = State->GetServerWorldTimeSeconds();
}

void UTownEnergyMotion::SnapImmediate(bool bCollapsed)
{
    FVector TiltAxis;
    ComputeFallAxes(TiltAxis);
    CollapseAlpha = bCollapsed ? 1.0 : 0.0;
    AnimTime = 0.;
    SettleTime = 0.;
    Height = 0.;
    Speed = 0.;
    AnimState = bCollapsed ? EAnimState::Collapsed : EAnimState::Floating;
    if (bCollapsed)
    {
        BodyOffset = FallCenterOffset;
        BodyQuat = FQuat(TiltAxis, FMath::DegreesToRadians(FallTiltDeg))
            * FQuat(FVector::UpVector, FMath::DegreesToRadians(FallAxialRollDeg));
    }
    else
    {
        BodyOffset = FVector::ZeroVector;
        BodyQuat = FQuat::Identity;
    }
    // Pre-initialize chain particles along the active anchor span, then settle with floor constraints.
    for (int32 I = 0; I < Runs; ++I)
    {
        FChain& C = Chains[I];
        const FVector Top = CrystalPivot + BodyOffset + BodyQuat.RotateVector(C.Upper - CrystalPivot);
        for (int32 J = 0; J <= Links; ++J)
        {
            const double A = double(J) / Links;
            FVector P = FMath::Lerp(Top, C.Lower, A);
            if (bCollapsed) P.Z = FMath::Max(P.Z - 42. * FMath::Sin(UE_DOUBLE_PI * A), PedestalFloorZ(P.X, P.Y));
            C.P[J] = C.Previous[J] = P;
        }
    }
    for (int32 StepIdx = 0; StepIdx < (bCollapsed ? 95 : 50); ++StepIdx) Integrate(1. / 60.);
    Pose();
    if (Iron && Iron->GetInstanceCount() == Instances.Num())
    {
        Iron->BatchUpdateInstancesTransforms(0, Instances, false, true, true);
    }
}

void UTownEnergyMotion::SetCondition(float Life, UMaterialInterface* Unpowered)
{
    if (!Quartz) return;
    const bool Offline = Life <= 0.f;
    const bool bFirstInit = PreviousLife < 0.f;
    if (bFirstInit || Offline != bDown)
    {
        Quartz->SetMaterial(0, Offline ? Unpowered : nullptr);
    }

    if (bFirstInit)
    {
        bDown = Offline;
        PreviousLife = Life;
        SnapImmediate(Offline);
        return;
    }

    if (Offline && !bDown)
    {
        // Transition: Floating -> Collapsing onto the stone plinth.
        bDown = true;
        AnimState = EAnimState::Collapsing;
        AnimTime = 0.;
        SettleTime = 1.6;
        SetComponentTickInterval(0.f);
        SetComponentTickEnabled(true);
    }
    else if (!Offline && bDown)
    {
        // Transition: Collapsed -> Restoring levitation animation back to floating.
        bDown = false;
        AnimState = EAnimState::Restoring;
        AnimTime = 0.;
        SettleTime = 1.4;
        Speed = 0.;
        Height = 0.;
        SetComponentTickInterval(0.f);
        SetComponentTickEnabled(true);
    }
    else if (!Offline && PreviousLife > Life && Life > 0.f)
    {
        // Non-lethal combat hit recoil while floating.
        Speed = FMath::Max(-32., Speed - 16.);
    }
    PreviousLife = Life;
}

void UTownEnergyMotion::SetViewDistanceSquared(double D)
{
    if (!Quartz || !Iron) return;
    const bool Near = D < FMath::Square(bWithinViewRange ? 5600. : 4900.);
    bWithinViewRange = Near;
    const bool bWantTick = NeedsActiveTick() || (Near && AnimState == EAnimState::Floating);
    const float Interval = NeedsActiveTick() ? 0.f : (D < FMath::Square(1650.) ? 0.f : 1.f / 24.f);
    if (GetComponentTickInterval() != Interval) SetComponentTickInterval(Interval);
    if (bWantTick != IsComponentTickEnabled())
    {
        Remainder = 0;
        if (bWantTick)
        {
            if (auto* State = GetWorld()->GetGameState()) Clock = State->GetServerWorldTimeSeconds();
        }
        SetComponentTickEnabled(bWantTick);
    }
}

void UTownEnergyMotion::UpdateBodyPose(double Step)
{
    FVector TiltAxis;
    ComputeFallAxes(TiltAxis);
    const double MaxTiltRad = FMath::DegreesToRadians(FallTiltDeg);
    const double MaxRollRad = FMath::DegreesToRadians(FallAxialRollDeg);

    if (AnimState == EAnimState::Floating)
    {
        const double Equilibrium = 6.9 * FMath::Sin(Clock * 1.54);
        Speed += ((Equilibrium - Height) * 26. - Speed * 7.6) * Step;
        Height = FMath::Clamp(Height + Speed * Step, -14., 10.);
        CollapseAlpha = 0.;
        BodyOffset = FVector(0., 0., Height);
        BodyQuat = FQuat::Identity;
        if (SettleTime > 0.) SettleTime = FMath::Max(0., SettleTime - Step);
        return;
    }

    if (AnimState == EAnimState::Collapsed)
    {
        CollapseAlpha = 1.;
        BodyOffset = FallCenterOffset;
        BodyQuat = FQuat(TiltAxis, MaxTiltRad) * FQuat(FVector::UpVector, MaxRollRad);
        if (SettleTime > 0.)
        {
            SettleTime = FMath::Max(0., SettleTime - Step);
            if (SettleTime <= 0.) SetComponentTickEnabled(false);
        }
        return;
    }

    if (AnimState == EAnimState::Collapsing)
    {
        AnimTime += Step;
        const double T = FMath::Clamp(AnimTime / CollapseDuration, 0., 1.);
        double Alpha = 0.;
        double BounceZ = 0.;
        double BounceTilt = 0.;
        double Tremble = 0.;
        if (T < 0.14)
        {
            const double U = T / 0.14;
            Alpha = 0.04 * U * U;
            Tremble = FMath::DegreesToRadians(1.6) * FMath::Sin(AnimTime * 52.) * (1. - U * 0.4);
        }
        else if (T < 0.74)
        {
            // Accelerating gravity topple onto the stone pedestal.
            const double U = (T - 0.14) / 0.60;
            Alpha = 0.04 + 0.96 * (U * U * (2.2 - 1.2 * U));
            Alpha = FMath::Clamp(Alpha, 0., 1.);
        }
        else
        {
            // Heavy stone impact bounce settling cleanly onto the plinth.
            const double U = (T - 0.74) / 0.26;
            const double Decay = FMath::Exp(-5.5 * U) * FMath::Abs(FMath::Sin(U * UE_DOUBLE_PI * 1.5));
            Alpha = 1.;
            BounceZ = 6.5 * Decay;
            BounceTilt = -FMath::DegreesToRadians(3.8) * Decay;
        }
        CollapseAlpha = Alpha;
        const double Tilt = MaxTiltRad * Alpha + BounceTilt + Tremble;
        const double Roll = MaxRollRad * Alpha;
        BodyOffset = FMath::Lerp(FVector(0., 0., Height), FallCenterOffset, Alpha) + FVector(0., 0., BounceZ);
        BodyQuat = FQuat(TiltAxis, Tilt) * FQuat(FVector::UpVector, Roll);

        if (T >= 1.)
        {
            AnimState = EAnimState::Collapsed;
            AnimTime = 0.;
            SettleTime = 1.6;
        }
        return;
    }

    // AnimState == EAnimState::Restoring (3-phase choreographed levitation & righting animation)
    AnimTime += Step;
    const double T = FMath::Clamp(AnimTime / RestoreDuration, 0., 1.);
    double Alpha = 1.;
    double ExtraLiftZ = 0.;
    double Tremble = 0.;
    double ExtraSpinRad = 0.;
    if (T < 0.20)
    {
        // Phase 1 (0.00 - 0.64s): Awakening resonance tremor + breakaway lift off the plinth.
        const double U = T / 0.20;
        const double Ease = U * U * (3. - 2. * U);
        Alpha = 1. - 0.05 * Ease;
        ExtraLiftZ = 14. * Ease;
        Tremble = FMath::DegreesToRadians(1.5) * FMath::Sin(AnimTime * 46.) * (1. - 0.3 * U);
    }
    else if (T < 0.80)
    {
        // Phase 2 (0.64 - 2.56s): Smooth quintic rise, righting, and majestic axial untwist.
        const double U = (T - 0.20) / 0.60;
        const double S = SmoothQuintic(U);
        Alpha = 0.95 * (1. - S);
        ExtraLiftZ = FMath::Lerp(14., 10.5, S) + 12. * FMath::Sin(U * UE_DOUBLE_PI);
        ExtraSpinRad = FMath::DegreesToRadians(48.0) * (1. - S) * FMath::Sin(U * UE_DOUBLE_PI);
    }
    else
    {
        // Phase 3 (2.56 - 3.20s): Buoyant overshoot settle seamlessly into living hover.
        const double U = (T - 0.80) / 0.20;
        const double S = SmoothQuintic(U);
        const double LiveHover = 6.9 * FMath::Sin(Clock * 1.54);
        Alpha = 0.;
        ExtraLiftZ = FMath::Lerp(10.5, LiveHover, S);
        Height = ExtraLiftZ;
        Speed = 0.;
    }
    CollapseAlpha = Alpha;
    const double Tilt = MaxTiltRad * Alpha + Tremble;
    const double Roll = MaxRollRad * Alpha + ExtraSpinRad;
    BodyOffset = FMath::Lerp(FVector::ZeroVector, FallCenterOffset, Alpha) + FVector(0., 0., ExtraLiftZ);
    BodyQuat = FQuat(TiltAxis, Tilt) * FQuat(FVector::UpVector, Roll);

    if (T >= 1.)
    {
        AnimState = EAnimState::Floating;
        AnimTime = 0.;
        SettleTime = 1.0;
        Height = 6.9 * FMath::Sin(Clock * 1.54);
        Speed = 0.;
    }
}

void UTownEnergyMotion::Integrate(double Step)
{
    Clock += Step;
    UpdateBodyPose(Step);

    const FVector CrystalCenter = CrystalPivot + BodyOffset;
    const FVector CrystalAxis = BodyQuat.RotateVector(FVector::UpVector).GetSafeNormal();
    const bool bKeepOutCrystal = CollapseAlpha > 0.25;
    const double KeepOutRadius = 78.0;

    for (int32 I = 0; I < Runs; ++I)
    {
        FChain& C = Chains[I];
        // Lock top link directly onto the rotating & translating harness D-ring eye.
        C.P[0] = CrystalCenter + BodyQuat.RotateVector(C.Upper - CrystalPivot);
        C.P[Links] = C.Lower;

        const double WindScale = 1. - 0.88 * CollapseAlpha;
        const double Air = WindScale * (20. * FMath::Sin(Clock * 1.73 + I * 1.62) + 8. * FMath::Cos(Clock * 2.21 + I));
        const FVector Acc = (FVector(0., 0., -981.) + C.Across * Air) * (Step * Step);
        for (int32 J = 1; J < Links; ++J)
        {
            const double FloorZ = PedestalFloorZ(C.P[J].X, C.P[J].Y);
            const bool bOnFloor = C.P[J].Z <= FloorZ + 0.8;
            const double Damp = bOnFloor ? 0.82 : 0.976;
            const FVector V = (C.P[J] - C.Previous[J]) * Damp;
            C.Previous[J] = C.P[J];
            C.P[J] += V + Acc;
            if (C.P[J].Z < FloorZ) C.P[J].Z = FloorZ;
        }

        // Alternating Gauss-Seidel distance + stone plinth floor + crystal body keep-out sweeps.
        for (int32 K = 0; K < 12; ++K)
        {
            for (int32 S = 0; S < Links; ++S)
            {
                const int32 J = (K & 1) ? Links - S - 1 : S;
                const FVector Segment = C.P[J + 1] - C.P[J];
                const double Size = Segment.Size();
                if (Size < .0001) continue;
                const FVector Correction = Segment * ((Size - C.Pitch) / Size);
                if (J) C.P[J] += Correction * (J == Links - 1 ? 1. : .5);
                if (J + 1 < Links) C.P[J + 1] -= Correction * (J == 0 ? 1. : .5);
            }
            for (int32 J = 1; J < Links; ++J)
            {
                const double FloorZ = PedestalFloorZ(C.P[J].X, C.P[J].Y);
                if (C.P[J].Z < FloorZ) C.P[J].Z = FloorZ;
                if (bKeepOutCrystal)
                {
                    const FVector Rel = C.P[J] - CrystalCenter;
                    const double Along = FMath::Clamp(FVector::DotProduct(Rel, CrystalAxis), -155., 155.);
                    const FVector Closest = CrystalCenter + CrystalAxis * Along;
                    FVector Out = C.P[J] - Closest;
                    const double Dist = Out.Size();
                    if (Dist < KeepOutRadius)
                    {
                        Out = Dist > 1. ? (Out / Dist) : FVector::UpVector;
                        if (Out.Z < 0.25) Out = (Out + FVector(0., 0., 0.55)).GetSafeNormal();
                        C.P[J] = Closest + Out * KeepOutRadius;
                        const double PostFloor = PedestalFloorZ(C.P[J].X, C.P[J].Y);
                        if (C.P[J].Z < PostFloor) C.P[J].Z = PostFloor;
                    }
                }
            }
        }
    }
}

void UTownEnergyMotion::Pose()
{
    const FVector RelLoc = Rest + CrystalPivot + BodyOffset - BodyQuat.RotateVector(CrystalPivot);
    Quartz->SetRelativeLocationAndRotation(RelLoc, BodyQuat);
    for (int32 I = 0; I < Runs; ++I)
    {
        const FChain& C = Chains[I];
        for (int32 J = 0; J < Links; ++J)
        {
            const FVector Axis = (C.P[J + 1] - C.P[J]).GetSafeNormal();
            const double Roll = (J % 2) * UE_DOUBLE_PI * .5 + .11 * FMath::Sin(J * .83 + I);
            FVector Ref = C.Across;
            if (FMath::Abs(FVector::DotProduct(Axis, Ref)) > 0.96) Ref = FVector::UpVector;
            const FVector Ortho = FVector::CrossProduct(Axis, Ref).GetSafeNormal();
            const FVector Side = FVector::CrossProduct(Ortho, Axis).GetSafeNormal();
            const FVector Width = Side * FMath::Cos(Roll) + Ortho * FMath::Sin(Roll);
            Instances[I * Links + J] = FTransform(FRotationMatrix::MakeFromXY(Axis, Width).ToQuat(),
                (C.P[J] + C.P[J + 1]) * .5, FVector(C.Pitch / 12.6, 1., 1.));
        }
    }
}

void UTownEnergyMotion::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTick)
{
    Super::TickComponent(DeltaTime, TickType, ThisTick);
    if (!Quartz || !Iron) return;
    if (!NeedsActiveTick() && !Quartz->WasRecentlyRendered(.45f)) return;
    constexpr double Step = 1. / 60.;
    Remainder = FMath::Min(Remainder + double(DeltaTime), 4. * Step);
    if (Remainder < Step) return;
    while (Remainder >= Step) { Integrate(Step); Remainder -= Step; }
    Pose();
    Iron->BatchUpdateInstancesTransforms(0, Instances, false, true, true);
    if (AnimState == EAnimState::Collapsed && SettleTime <= 0.)
    {
        // Crystal and chains have completely settled on the stone plinth; stop ticking until repaired!
        SetComponentTickEnabled(false);
    }
}
