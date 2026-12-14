#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/BoneReference.h"
#include "BonePose.h"

namespace RifleFireSelector
{
inline constexpr const TCHAR* AutoSound2DPath = TEXT("/Game/Weapons/RifleFireSelectorAudio_20261214/SW_Rifle_FireSelector_Auto.SW_Rifle_FireSelector_Auto");
inline constexpr const TCHAR* SemiSound2DPath = TEXT("/Game/Weapons/RifleFireSelectorAudio_20261214/SW_Rifle_FireSelector_Semi.SW_Rifle_FireSelector_Semi");
inline constexpr const TCHAR* AutoSound3DPath = TEXT("/Game/Weapons/RifleFireSelectorAudio_20261214/SW_Rifle_FireSelector_Auto_3D.SW_Rifle_FireSelector_Auto_3D");
inline constexpr const TCHAR* SemiSound3DPath = TEXT("/Game/Weapons/RifleFireSelectorAudio_20261214/SW_Rifle_FireSelector_Semi_3D.SW_Rifle_FireSelector_Semi_3D");

// Compact, crisp rifle fire-selector timing (non-blocking, zero wrist distortion).
inline constexpr float Duration = 0.28f;
inline constexpr float DetentTime = 0.068f;

inline float SmootherStep(float Edge0, float Edge1, float X)
{
    const float T = FMath::Clamp((X - Edge0) / FMath::Max(1e-4f, Edge1 - Edge0), 0.f, 1.f);
    return T * T * T * (T * (T * 6.f - 15.f) + 10.f);
}

inline FQuat LocalEulerDelta(float RollXDeg, float PitchYDeg, float YawZDeg)
{
    const FQuat Qx(FVector::XAxisVector, FMath::DegreesToRadians(RollXDeg));
    const FQuat Qy(FVector::YAxisVector, FMath::DegreesToRadians(PitchYDeg));
    const FQuat Qz(FVector::ZAxisVector, FMath::DegreesToRadians(YawZDeg));
    return (Qz * Qy * Qx).GetNormalized();
}

/**
 * Evaluates both the subtle anatomical right-thumb selector flick (thumb_01/02/03_r only,
 * 0 deg wrist/hand twist, verified clear outside left receiver wall) and the synchronized
 * rifle viewmodel micro-cant + damped metallic detent tremor.
 */
inline bool Evaluate(
    float Elapsed,
    bool bToAutomatic,
    float AdsAlpha,
    FQuat OutThumbDelta[3],
    FVector& OutViewLoc,
    FQuat& OutViewRot,
    float& OutThumbWeight)
{
    if (Elapsed < 0.f || Elapsed >= Duration)
    {
        OutThumbWeight = 0.f;
        OutThumbDelta[0] = OutThumbDelta[1] = OutThumbDelta[2] = FQuat::Identity;
        OutViewLoc = FVector::ZeroVector;
        OutViewRot = FQuat::Identity;
        return false;
    }

    // 1. Right-thumb reach + crisp detent flick + smooth return (C2 endpoints, zero pop).
    const float ReachIn = SmootherStep(0.0f, 0.055f, Elapsed);
    const float ReturnOut = 1.0f - SmootherStep(0.115f, Duration, Elapsed);
    const float BaseEnvelope = ReachIn * ReturnOut;

    // Asymmetric detent flick pulse centered right across DetentTime (0.068s).
    const float FlickIn = SmootherStep(0.048f, 0.074f, Elapsed);
    const float FlickOut = 1.0f - SmootherStep(0.088f, 0.165f, Elapsed);
    const float FlickPulse = FlickIn * FlickOut;

    // Verified Manny M4/HK416 right-thumb local axes:
    //   +Z (Yaw) lifts thumb tip cleanly UP (+Z) and slightly OUTWARD (+X) clear of receiver wall.
    //   +Y (Pitch) keeps thumb_02_r gently outside the grip backstrap (zero glove/receiver clipping).
    const float T1Y = 3.0f * BaseEnvelope;
    const float T1Z = 15.0f * BaseEnvelope + (bToAutomatic ? -4.0f : 6.0f) * FlickPulse;
    const float T2Z = 12.0f * BaseEnvelope + (bToAutomatic ?  3.0f : 5.0f) * FlickPulse;
    const float T3Z = 10.0f * BaseEnvelope + (bToAutomatic ?  5.0f : 4.0f) * FlickPulse;

    OutThumbDelta[0] = LocalEulerDelta(0.f, T1Y, T1Z);
    OutThumbDelta[1] = LocalEulerDelta(0.f, 0.f, T2Z);
    OutThumbDelta[2] = LocalEulerDelta(0.f, 0.f, T3Z);
    OutThumbWeight = BaseEnvelope;

    // 2. Subtle ergonomic weapon cant + crisp metallic detent micro-tremor (camera space: +X Fwd, +Y Right, +Z Up).
    const float ClampedAds = FMath::Clamp(AdsAlpha, 0.f, 1.f);
    const float CantAdsScale = FMath::Lerp(1.0f, 0.24f, ClampedAds);
    const float JoltAdsScale = FMath::Lerp(1.0f, 0.36f, ClampedAds);
    const float Dir = bToAutomatic ? -1.0f : 1.0f;

    const float CantRise = SmootherStep(0.0f, 0.068f, Elapsed);
    const float CantFall = 1.0f - SmootherStep(0.075f, Duration, Elapsed);
    const float CantEnv = CantRise * CantFall;

    float PitchDeg = (0.28f * Dir) * CantEnv * CantAdsScale;
    float YawDeg   = -0.32f * CantEnv * CantAdsScale;
    float RollDeg  = (1.45f + 0.25f * Dir) * CantEnv * CantAdsScale;
    FVector LocCm  = FVector(-0.16f, -0.12f, 0.14f) * CantEnv * CantAdsScale;

    if (Elapsed >= DetentTime)
    {
        const float Dt = Elapsed - DetentTime;
        const float TailFade = 1.0f - SmootherStep(Duration - 0.06f, Duration, Elapsed);
        const float Decay = FMath::Exp(-26.0f * Dt) * TailFade;
        const float Ring = Decay * FMath::Sin(2.f * PI * 29.0f * Dt);
        const float Kick = FMath::Exp(-42.0f * Dt) * (1.f - FMath::Exp(-220.0f * Dt)) * TailFade;

        PitchDeg += (-0.32f * Kick + 0.22f * Ring) * JoltAdsScale;
        RollDeg  += ( 0.48f * Kick - 0.34f * Ring) * JoltAdsScale;
        YawDeg   += ( 0.14f * Dir * Kick + 0.10f * Ring) * JoltAdsScale;
        LocCm    += FVector(
            -0.04f * Kick,
            -0.07f * Kick + 0.045f * Ring,
            -0.06f * Kick + 0.040f * Ring) * JoltAdsScale;
    }

    OutViewLoc = LocCm;
    OutViewRot = FRotator(PitchDeg, YawDeg, RollDeg).Quaternion().GetNormalized();
    return true;
}
} // namespace RifleFireSelector

/**
 * Lightweight 1P procedural right-thumb selector flick node for rifles.
 * Modifies only thumb_01_r / thumb_02_r / thumb_03_r in local bone space (zero hand/wrist distortion).
 */
struct FRifleFireSelectorNode : FAnimNode_Base
{
    FPoseLink Source;
    float Weight = 0.f;
    FQuat ThumbDelta[3] = { FQuat::Identity, FQuat::Identity, FQuat::Identity };

    FRifleFireSelectorNode()
    {
        Thumb[0].BoneName = TEXT("thumb_01_r");
        Thumb[1].BoneName = TEXT("thumb_02_r");
        Thumb[2].BoneName = TEXT("thumb_03_r");
    }

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
    {
        Source.Initialize(Context);
    }

    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        const FReferenceSkeleton& Ref = Bones.GetReferenceSkeleton();
        for (int32 I = 0; I < 3; ++I)
        {
            if (Ref.FindBoneIndex(Thumb[I].BoneName) != INDEX_NONE)
            {
                Thumb[I].Initialize(Bones);
            }
        }
    }

    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
    {
        Source.Update(Context);
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if (Weight <= UE_SMALL_NUMBER) return;
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        for (int32 I = 0; I < 3; ++I)
        {
            if (!Thumb[I].IsValidToEvaluate(Bones)) continue;
            const FCompactPoseBoneIndex Idx = Thumb[I].GetCompactPoseIndex(Bones);
            FTransform& Xf = Output.Pose[Idx];
            Xf.SetRotation((Xf.GetRotation() * ThumbDelta[I]).GetNormalized());
        }
    }

private:
    FBoneReference Thumb[3];
};
