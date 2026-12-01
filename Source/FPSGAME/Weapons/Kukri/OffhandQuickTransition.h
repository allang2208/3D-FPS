#pragma once
#include "CoreMinimal.h"
#include "OffhandKukriAuthoredPose.h"
#include "OffhandKukriAuthoredStrike.h"
#include "OffhandKukriAuthoredUppercut.h"

/**
 * Continuous C1/C2 transition helpers for mixed main-hand + off-hand blade/hatchet quick melee.
 * Preserves every authored keyframe (especially strike contact at 0.250 s) while eliminating
 * entry/exit velocity kicks, ADS/sprint framing snaps, and staff below-frame rig teleports.
 */
namespace OffhandQuickTransition
{
    inline constexpr float PistolFramingBlendIn = 0.11f;
    inline constexpr float PistolReturnBlend = 0.16f;
    inline constexpr float PistolKukriEntryBlend = 0.11f;
    inline constexpr float PistolKukriExitBlend = 0.12f;
    inline constexpr float PistolKukriCancelBlend = 0.16f;
    inline constexpr float PistolAxeEntryRelBlend = 0.14f;
    inline constexpr float PistolAxeExitBlend = 0.12f;
    inline constexpr float PistolAxeCancelBlend = 0.14f;
    inline constexpr float StaffAxeEntryBlend = 0.14f;
    inline constexpr float StaffAxeExitBlend = 0.10f;
    inline constexpr float StaffAxeCancelBlend = 0.14f;
    // Staff + Kukri direct in-frame join/leave anchors on OffhandKukriStrike's clock:
    // t=0.167 is the natural left-side windup apex; t=0.267 is the post-contact recoil hold
    // (Keys[5..9] share a constant donor framing, avoiding the 65 deg pistol-return framing swing).
    inline constexpr float StaffKukriJoinAt = 0.167f;
    inline constexpr float StaffKukriLeaveAt = 0.267f;

    inline float Quintic(float X)
    {
        const float U = FMath::Clamp(X, 0.f, 1.f);
        return U * U * U * (U * (U * 6.f - 15.f) + 10.f);
    }

    inline float QuinticRange(float A, float B, float T)
    {
        return Quintic((T - A) / FMath::Max(B - A, 1e-4f));
    }

    inline double MonotoneTangent(double Before, double Value, double After, double H0, double H1)
    {
        const double A = (Value - Before) / FMath::Max(H0, 1e-5);
        const double B = (After - Value) / FMath::Max(H1, 1e-5);
        if (A * B <= 0.) return 0.;
        const double W0 = 2. * H1 + H0;
        const double W1 = H1 + 2. * H0;
        return (W0 + W1) / (W0 / A + W1 / B);
    }

    /**
     * Monotone cubic Hermite (PCHIP) sampling of OffhandKukriStrike::Keys.
     * Passes through every authored keyframe with zero overshoot and zero endpoint velocity.
     */
    inline void SampleStrikePose(float T, FVector& Wrist, FQuat& Hand, FVector& Shoulder, FVector& Pole, FTransform& Framing)
    {
        namespace S = OffhandKukriStrike;
        if (T <= S::Keys[0].T)
        {
            Wrist = S::Keys[0].Wrist; Hand = S::Keys[0].Hand;
            Shoulder = S::Keys[0].Shoulder; Pole = S::Keys[0].Pole; Framing = S::Keys[0].Framing;
            return;
        }
        if (T >= S::Keys[S::KeyCount - 1].T)
        {
            const S::FKey& Last = S::Keys[S::KeyCount - 1];
            Wrist = Last.Wrist; Hand = Last.Hand;
            Shoulder = Last.Shoulder; Pole = Last.Pole; Framing = Last.Framing;
            return;
        }
        int32 I = 0;
        while (I < S::KeyCount - 2 && T >= S::Keys[I + 1].T) ++I;
        const double Span = FMath::Max(double(S::Keys[I + 1].T - S::Keys[I].T), 1e-4);
        const float U = FMath::Clamp(float((double(T) - S::Keys[I].T) / Span), 0.f, 1.f);

        auto EvalVec = [&](auto Getter) -> FVector
        {
            FVector Out;
            for (int32 Axis = 0; Axis < 3; ++Axis)
            {
                const double A = Getter(S::Keys[I])[Axis];
                const double B = Getter(S::Keys[I + 1])[Axis];
                const double DA = (I == 0) ? 0. : MonotoneTangent(
                    Getter(S::Keys[I - 1])[Axis], A, B,
                    S::Keys[I].T - S::Keys[I - 1].T, Span);
                const double DB = (I + 1 == S::KeyCount - 1) ? 0. : MonotoneTangent(
                    A, B, Getter(S::Keys[I + 2])[Axis],
                    Span, S::Keys[I + 2].T - S::Keys[I + 1].T);
                Out[Axis] = FMath::CubicInterp(A, DA * Span, B, DB * Span, U);
            }
            return Out;
        };

        // Interpolate the left wrist in camera space (around the donor right hand) so large
        // donor-pistol framing rotations (e.g. Keys[9]->Keys[10], ~65 deg) cannot bow the wrist
        // path outward mid-interval. At every keyframe this reproduces Keys[I].Wrist identically.
        static const FVector DonorNative = S::Keys[0].Framing.InverseTransformPosition(FVector(21.894, 8.746, -10.291));
        const FVector CamWrist = EvalVec([&](const S::FKey& K) { return K.Framing.TransformPosition(DonorNative) + K.Wrist; });
        Shoulder = EvalVec([](const S::FKey& K) { return K.Shoulder; });
        Pole = EvalVec([](const S::FKey& K) { return K.Pole; });
        const FVector FrameLoc = EvalVec([](const S::FKey& K) { return K.Framing.GetLocation(); });

        // Smooth rotational acceleration at start (0->1) and deceleration at end (N-2->N-1).
        float RotU = U;
        if (I == 0) RotU = U * U * (2.f - U); // Zero start derivative, unit end slope
        else if (I + 1 == S::KeyCount - 1) RotU = 1.f - (1.f - U) * (1.f - U) * (1.f + U); // Zero end derivative
        Hand = FQuat::Slerp(S::Keys[I].Hand, S::Keys[I + 1].Hand, RotU).GetNormalized();
        const FQuat FrameRot = FQuat::Slerp(S::Keys[I].Framing.GetRotation(), S::Keys[I + 1].Framing.GetRotation(), RotU).GetNormalized();
        Framing = FTransform(FrameRot, FrameLoc);
        Wrist = CamWrist - Framing.TransformPosition(DonorNative);
    }

    inline float SampleStrikeClavicle(float T)
    {
        namespace S = OffhandKukriStrike;
        if (T <= S::Keys[0].T) return S::Keys[0].Clavicle;
        if (T >= S::Keys[S::KeyCount - 1].T) return S::Keys[S::KeyCount - 1].Clavicle;
        int32 I = 0;
        while (I < S::KeyCount - 2 && T >= S::Keys[I + 1].T) ++I;
        const double Span = FMath::Max(double(S::Keys[I + 1].T - S::Keys[I].T), 1e-4);
        const float U = FMath::Clamp(float((double(T) - S::Keys[I].T) / Span), 0.f, 1.f);
        const double A = S::Keys[I].Clavicle;
        const double B = S::Keys[I + 1].Clavicle;
        const double DA = (I == 0) ? 0. : MonotoneTangent(S::Keys[I - 1].Clavicle, A, B, S::Keys[I].T - S::Keys[I - 1].T, Span);
        const double DB = (I + 1 == S::KeyCount - 1) ? 0. : MonotoneTangent(A, B, S::Keys[I + 2].Clavicle, Span, S::Keys[I + 2].T - S::Keys[I + 1].T);
        return float(FMath::Clamp(FMath::CubicInterp(A, DA * Span, B, DB * Span, U), 0., 1.));
    }

    /**
     * Shortest-arc kukri grip interpolation between reverse thrust grip (Weight=0)
     * and native forward grip (Weight=1), with a subtle palm-clearance arc during mid-flip.
     */
    inline FTransform KukriGripForWeight(float ForwardWeight)
    {
        const float W = FMath::Clamp(ForwardWeight, 0.f, 1.f);
        if (W <= UE_SMALL_NUMBER) return OffhandKukriPose::KukriInHand;
        if (W >= 1.f - UE_SMALL_NUMBER) return OffhandKukriUpper::KukriInHand;
        const FTransform& Rev = OffhandKukriPose::KukriInHand;
        const FTransform& Fwd = OffhandKukriUpper::KukriInHand;
        FQuat QRev = Rev.GetRotation().GetNormalized();
        FQuat QFwd = Fwd.GetRotation().GetNormalized();
        if ((QRev | QFwd) < 0.f) QFwd = QFwd * -1.f;
        const FQuat Rot = FQuat::Slerp(QRev, QFwd, W).GetNormalized();
        FVector Loc = FMath::Lerp(Rev.GetLocation(), Fwd.GetLocation(), W);
        // Gentle outward clearance (~1.2 cm peak) as the blade rolls past the palm.
        Loc += FVector(0.f, -1.2f, 0.4f) * FMath::Sin(PI * W);
        return FTransform(Rot, Loc);
    }
}
