#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/BoneReference.h"
#include "HAL/IConsoleManager.h"
#include "TwoBoneIK.h"
#include "DanWesson715WeaponAssets.h"

namespace RevolverReloadKinetic
{
    inline TAutoConsoleVariable<float> CVarKineticScale(
        TEXT("fps.RevolverReloadKineticScale"),
        1.0f,
        TEXT("COD-style weapon weight, impulse punch, and mechanical shiver scale on single-wield DW715/RSh-12 reloads (0=off, 1=default)."),
        ECVF_Default);

    struct FSample
    {
        // Degrees in UE component frame (+Pitch=muzzle up, +Roll=bank left, +Yaw=muzzle left)
        FVector RotDeg = FVector::ZeroVector;
        // Centimetres in UE component frame (+X=left, +Y=forward, +Z=up)
        FVector ShiftCm = FVector::ZeroVector;
        // Extra metallic stop rebound along WPN_Crane open hinge axis (degrees)
        float CraneBounceDeg = 0.f;
        // Support-hand rigid coupling [0.12..1.0]; strictly 1.0 during all contact/loading phases
        float LeftCouple = 1.f;
    };

    inline float SmoothStep(float A, float B, float X)
    {
        if (B <= A) return X >= B ? 1.f : 0.f;
        const float U = FMath::Clamp((X - A) / (B - A), 0.f, 1.f);
        return U * U * (3.f - 2.f * U);
    }

    // Underdamped 2nd-order impulse response normalized to peak ~1.0, smoothly tapered to 0 by MaxDur.
    inline float DampedImpulse(float Dt, float Omega, float Zeta, float MaxDur = 0.45f)
    {
        if (Dt <= 0.f || Dt >= MaxDur) return 0.f;
        const float S = FMath::Sqrt(FMath::Max(1e-4f, 1.f - Zeta * Zeta));
        const float Wd = Omega * S;
        const float TPk = FMath::Atan2(S, FMath::Max(1e-4f, Zeta)) / Wd;
        const float Pk = FMath::Exp(-Zeta * Omega * TPk) * FMath::Sin(Wd * TPk);
        const float Val = (FMath::Exp(-Zeta * Omega * Dt) * FMath::Sin(Wd * Dt)) / FMath::Max(Pk, 1e-4f);
        const float Taper = 1.f - SmoothStep(MaxDur * 0.65f, MaxDur, Dt);
        return Val * Taper;
    }

    inline float Bell(float T, float Center, float HalfW)
    {
        const float D = FMath::Abs(T - Center);
        if (D >= HalfW || HalfW <= UE_SMALL_NUMBER) return 0.f;
        const float U = D / HalfW;
        const float V = 1.f - U * U;
        return V * V;
    }

    inline float AnticAndPunch(
        float T, float T0, float AnticLead, float AnticAmp,
        float PunchAmp, float Omega, float Zeta, float MaxDur = 0.42f,
        float RattleAmp = 0.f, float RattleOmega = 72.f)
    {
        float Out = 0.f;
        if (AnticLead > 0.f && FMath::Abs(AnticAmp) > UE_SMALL_NUMBER)
        {
            const float Half = AnticLead * 0.52f;
            Out += AnticAmp * Bell(T, T0 - Half, Half);
        }
        const float Dt = T - T0;
        if (Dt > 0.f && Dt < MaxDur)
        {
            Out += PunchAmp * DampedImpulse(Dt, Omega, Zeta, MaxDur);
            if (FMath::Abs(RattleAmp) > UE_SMALL_NUMBER && Dt < 0.18f)
            {
                Out += RattleAmp * DampedImpulse(Dt, RattleOmega, 0.20f, 0.18f);
            }
        }
        return Out;
    }

    inline FSample Evaluate(float T, float Duration, bool bSpeedloader, bool bEmpty, int32 Count, float MassScale = 1.f)
    {
        FSample R;
        const float Env = SmoothStep(0.00f, 0.065f, T) * (1.f - SmoothStep(FMath::Max(0.07f, Duration - 0.085f), Duration, T));
        if (Env <= 1e-5f || MassScale <= 1e-5f) return R;

        using namespace DanWesson715WeaponAssets;
        const float Scale = bSpeedloader ? (EmptyReload / NormalReload) : 1.f;
        const float TOpen = Open * Scale;
        const float TEject = Eject * Scale;
        const float TClose = bSpeedloader ? (Close * Scale) : (Duration - SingleCloseTail + SingleCloseContact);

        float Pitch = 0.f, Roll = 0.f, Yaw = 0.f;
        float SLeft = 0.f, SFwd = 0.f, SUp = 0.f;
        float CraneB = 0.f;

        // 1. OPEN FLICK: pre-load wind-up -> explosive left bank whip -> steel crane stop rebound
        const float OHit = TOpen - 0.025f;
        Roll   += AnticAndPunch(T, OHit, 0.14f, -4.8f, +12.0f, 33.f, 0.25f, 0.42f, +2.1f, 68.f);
        Yaw    += AnticAndPunch(T, OHit, 0.14f, -2.2f,  +5.2f, 32.f, 0.27f, 0.38f, +0.9f, 66.f);
        Pitch  += AnticAndPunch(T, OHit, 0.12f, -2.4f,  +3.9f, 33.f, 0.28f, 0.36f, +1.1f, 72.f);
        SLeft  += AnticAndPunch(T, OHit, 0.14f, -0.58f, +1.35f, 32.f, 0.26f, 0.38f);
        SFwd   += AnticAndPunch(T, OHit, 0.12f, -0.25f, +0.60f, 31.f, 0.30f, 0.34f);
        SUp    += AnticAndPunch(T, OHit, 0.12f, -0.38f, +1.05f, 33.f, 0.26f, 0.36f);
        CraneB += DampedImpulse(T - (TOpen + 0.004f), 50.f, 0.22f, 0.24f) * 4.0f;

        // 2. PALM EJECT SLAP: signature forceful downward punch when palm strikes extractor rod
        if (bEmpty || bSpeedloader)
        {
            const float EHit = TEject - 0.01f;
            Pitch  += AnticAndPunch(T, EHit, 0.14f, +3.6f, -12.4f, 31.f, 0.24f, 0.42f, -2.3f, 74.f);
            Roll   += AnticAndPunch(T, EHit, 0.12f, -1.9f,  +6.8f, 32.f, 0.26f, 0.38f, +1.4f, 70.f);
            Yaw    += AnticAndPunch(T, EHit, 0.12f, +1.3f,  -3.9f, 30.f, 0.28f, 0.36f);
            SLeft  += AnticAndPunch(T, EHit, 0.12f, +0.28f, -0.82f, 30.f, 0.27f, 0.36f);
            SFwd   += AnticAndPunch(T, EHit, 0.13f, +0.38f, -1.78f, 31.f, 0.25f, 0.38f);
            SUp    += AnticAndPunch(T, EHit, 0.14f, +0.70f, -2.75f, 30.f, 0.24f, 0.42f, -0.36f, 74.f);
        }

        // 3. SPEEDLOADER: dock contact -> knob release torque & 6-round drop weight -> crisp withdraw
        if (bSpeedloader)
        {
            const float TIns = Insert * Scale;
            const float TSeat = Seat * Scale;
            const float TWd = 2.68f * Scale;

            Pitch  += AnticAndPunch(T, TIns - 0.015f, 0.10f, +1.6f, -5.0f, 35.f, 0.26f, 0.30f, -1.3f, 72.f);
            Roll   += AnticAndPunch(T, TIns - 0.015f, 0.10f, +1.7f, -5.6f, 34.f, 0.27f, 0.30f, -1.1f, 68.f);
            Yaw    += AnticAndPunch(T, TIns - 0.015f, 0.10f, -1.1f, +3.5f, 33.f, 0.28f, 0.28f);
            SLeft  += AnticAndPunch(T, TIns - 0.015f, 0.10f, +0.22f, -0.98f, 34.f, 0.27f, 0.28f);
            SFwd   += AnticAndPunch(T, TIns - 0.015f, 0.10f, -0.22f, +1.02f, 35.f, 0.26f, 0.28f);
            SUp    += AnticAndPunch(T, TIns - 0.015f, 0.10f, +0.20f, -0.60f, 34.f, 0.28f, 0.26f);

            Pitch  += AnticAndPunch(T, TSeat - 0.01f, 0.08f, -1.3f, +4.8f, 38.f, 0.24f, 0.32f, +1.6f, 76.f);
            Roll   += AnticAndPunch(T, TSeat - 0.01f, 0.08f, -2.0f, +7.8f, 37.f, 0.24f, 0.34f, +1.7f, 70.f);
            Yaw    += AnticAndPunch(T, TSeat - 0.01f, 0.08f, +1.0f, -3.1f, 35.f, 0.26f, 0.30f);
            SLeft  += AnticAndPunch(T, TSeat - 0.01f, 0.08f, -0.16f, +0.60f, 35.f, 0.26f, 0.28f);
            SFwd   += AnticAndPunch(T, TSeat - 0.01f, 0.08f, -0.16f, +0.82f, 37.f, 0.25f, 0.30f);
            SUp    += AnticAndPunch(T, TSeat - 0.01f, 0.08f, +0.16f, -1.04f, 36.f, 0.25f, 0.30f, -0.26f, 72.f);

            Roll   += DampedImpulse(T - TWd, 28.f, 0.35f, 0.26f) * -2.9f;
            Pitch  += DampedImpulse(T - TWd, 28.f, 0.35f, 0.26f) * +2.2f;
            SFwd   += DampedImpulse(T - TWd, 28.f, 0.36f, 0.24f) * -0.50f;
        }
        // 4. SINGLE-ROUND: organic per-round variance + tactile brass seating push + metallic click shiver
        else
        {
            const float Begin = SingleLoopBegin(bEmpty);
            static constexpr float VarTable[6] = {1.00f, 0.90f, 1.08f, 0.94f, 1.06f, 1.14f};
            static constexpr float RollAsym[6] = {1.00f, 0.85f, 1.13f, 0.90f, 1.09f, 1.16f};
            const int32 ClampedCount = FMath::Clamp(Count, 1, 6);
            for (int32 Idx = 0; Idx < ClampedCount; ++Idx)
            {
                const float TS = Begin + Idx * SingleStep + SingleSeat;
                if (FMath::Abs(T - TS) > 0.55f) continue;
                const float V = VarTable[Idx % 6] * (Idx == ClampedCount - 1 ? 1.12f : 1.0f);
                const float VA = RollAsym[Idx % 6];

                Pitch += Bell(T, TS - 0.24f, 0.22f) * (+2.0f * V);
                Roll  += Bell(T, TS - 0.24f, 0.22f) * (+2.4f * VA);
                SUp   += Bell(T, TS - 0.24f, 0.22f) * (+0.35f * V);

                Pitch += AnticAndPunch(T, TS - 0.01f, 0.09f, +1.1f * V, -5.0f * V, 37.f, 0.25f, 0.32f, -1.40f * V, 76.f);
                Roll  += AnticAndPunch(T, TS - 0.01f, 0.09f, +1.2f * VA, -4.1f * VA, 36.f, 0.26f, 0.32f, -1.15f * VA, 72.f);
                Yaw   += AnticAndPunch(T, TS - 0.01f, 0.09f, -0.65f * V, +2.3f * V, 34.f, 0.28f, 0.28f);
                SLeft += AnticAndPunch(T, TS - 0.01f, 0.08f, +0.14f * V, -0.54f * V, 35.f, 0.27f, 0.28f);
                SFwd  += AnticAndPunch(T, TS - 0.01f, 0.09f, -0.20f * V, +0.96f * V, 37.f, 0.25f, 0.30f);
                SUp   += AnticAndPunch(T, TS - 0.01f, 0.09f, +0.15f * V, -0.65f * V, 36.f, 0.26f, 0.30f);
            }
        }

        // 5. CLOSE WRIST-FLICK SLAM: strong wind-up -> steel latch hard stop -> crisp lock shiver -> regrip catch
        const float CHit = TClose - 0.015f;
        Roll   += AnticAndPunch(T, CHit, 0.15f, +6.6f, -14.2f, 35.f, 0.23f, 0.42f, -2.8f, 78.f);
        Yaw    += AnticAndPunch(T, CHit, 0.15f, +3.0f,  -6.0f, 34.f, 0.25f, 0.40f, -1.2f, 74.f);
        Pitch  += AnticAndPunch(T, CHit, 0.14f, +2.6f,  -5.8f, 35.f, 0.25f, 0.40f, -1.6f, 78.f);
        SLeft  += AnticAndPunch(T, CHit, 0.15f, +0.80f, -1.68f, 34.f, 0.24f, 0.40f);
        SFwd   += AnticAndPunch(T, CHit, 0.14f, +0.32f, -0.92f, 33.f, 0.26f, 0.36f);
        SUp    += AnticAndPunch(T, CHit, 0.14f, +0.48f, -1.25f, 34.f, 0.25f, 0.38f);

        const float TRegrip = FMath::Min(Duration - 0.16f, TClose + 0.25f);
        if (TRegrip > TClose + 0.10f)
        {
            Pitch += DampedImpulse(T - TRegrip, 28.f, 0.40f, 0.24f) * +2.3f;
            Roll  += DampedImpulse(T - TRegrip, 28.f, 0.40f, 0.24f) * +1.8f;
            SUp   += DampedImpulse(T - TRegrip, 28.f, 0.42f, 0.22f) * +0.35f;
        }

        // 6. ORGANIC HEAVY-IRON HAND LIFE (incommensurate harmonics break "bench-vise" stiffness)
        const float MidEnv = SmoothStep(0.18f, 0.45f, T)
            * (1.f - SmoothStep(FMath::Max(0.50f, Duration - 0.45f), FMath::Max(0.55f, Duration - 0.12f), T));
        const float TwoPi = 2.f * PI;
        const float W1 = FMath::Sin(TwoPi * 0.73f * T + 0.4f);
        const float W2 = FMath::Sin(TwoPi * 1.27f * T + 1.9f);
        const float W3 = FMath::Sin(TwoPi * 2.13f * T + 3.1f);
        const float W4 = FMath::Sin(TwoPi * 3.41f * T + 0.8f);
        Pitch += MidEnv * (0.78f * W1 + 0.40f * W2 + 0.20f * W3 + 0.10f * W4);
        Roll  += MidEnv * (0.98f * FMath::Cos(TwoPi * 0.61f * T + 0.7f) + 0.46f * W2 + 0.22f * W4);
        Yaw   += MidEnv * (0.58f * W2 - 0.30f * W1 + 0.16f * W3);
        SLeft += MidEnv * (0.20f * W2 + 0.09f * W4);
        SFwd  += MidEnv * (0.18f * W1 - 0.08f * W3);
        SUp   += MidEnv * (0.24f * FMath::Sin(TwoPi * 0.89f * T + 1.1f) + 0.10f * W3);

        // Support-hand coupling: 1.0 during ALL contact/loading phases, drops to 0.12 only on detached flicks
        const float OpenDetach = SmoothStep(0.14f, 0.24f, T) * (1.f - SmoothStep(TOpen + 0.02f, TOpen + 0.14f, T));
        const float CloseStart = TClose - 0.26f;
        const float CloseDetach = SmoothStep(CloseStart, CloseStart + 0.10f, T)
            * (1.f - SmoothStep(TClose + 0.12f, FMath::Min(Duration - 0.06f, TClose + 0.32f), T));
        R.LeftCouple = 1.f - 0.88f * FMath::Max(OpenDetach, CloseDetach);

        const float Gain = Env * MassScale;
        R.RotDeg = FVector(Pitch, Roll, Yaw) * Gain;
        R.ShiftCm = FVector(SLeft, SFwd, SUp) * Gain;
        R.CraneBounceDeg = CraneB * Gain;
        return R;
    }
}

// Post-ActionProfile kinetic layer for single-wield DW715 & RSh-12 reloads (all 22 clips + all 5 RSh-12 profiles).
// Preserves exact 0.000 mm PalmClearance, speedloader/chamber seating, RSh-12 grip deltas, and start/end seams.
struct FRevolverReloadKineticNode final : FAnimNode_Base
{
    FPoseLink Source;
    bool bActive = false;
    bool bSpeedloader = false;
    bool bEmpty = true;
    int32 Count = 6;
    float Time = 0.f;
    float Duration = 0.f;
    float MassScale = 1.f;
    TWeakObjectPtr<UAnimSequence> CachedClip;
    bool bCachedSupported = false;
    bool bCachedSpeed = false;
    bool bCachedEmpty = true;
    int32 CachedCount = 6;
    float CachedDuration = 0.f;

    FBoneReference Gun, Crane, Loader, RightHand, LeftHand, IkHandR, IkHandL;
    FBoneReference TwistR1, TwistR2, TwistL1, TwistL2;

    FRevolverReloadKineticNode()
    {
        Gun.BoneName = TEXT("WPN_root");
        Crane.BoneName = TEXT("WPN_Crane");
        Loader.BoneName = TEXT("WPN_Loader");
        RightHand.BoneName = TEXT("hand_r");
        LeftHand.BoneName = TEXT("hand_l");
        IkHandR.BoneName = TEXT("ik_hand_r");
        IkHandL.BoneName = TEXT("ik_hand_l");
        TwistR1.BoneName = TEXT("lowerarm_twist_01_r");
        TwistR2.BoneName = TEXT("lowerarm_twist_02_r");
        TwistL1.BoneName = TEXT("lowerarm_twist_01_l");
        TwistL2.BoneName = TEXT("lowerarm_twist_02_l");
    }

    void Configure(UAnimSequence* Clip, float Seconds, bool bEnable, bool bHeavyRSH12)
    {
        if (!bEnable || !Clip)
        {
            bActive = false;
            return;
        }
        if (CachedClip.Get() != Clip)
        {
            CachedClip = Clip;
            bCachedSupported = false;
            bCachedSpeed = false;
            bCachedEmpty = true;
            CachedCount = 6;
            CachedDuration = Clip->GetPlayLength();
            const FString Name = Clip->GetName();
            if (Name.StartsWith(TEXT("A_DW715_speed_")) && !Name.Equals(TEXT("A_DW715_speed_cod")))
            {
                bCachedSupported = true;
                bCachedSpeed = true;
                bCachedEmpty = true;
                CachedCount = 6;
            }
            else if (Name.StartsWith(TEXT("A_DW715_single_")) && !Name.StartsWith(TEXT("A_DW715_single_cod_")))
            {
                // Format: A_DW715_single_<StartLive>_<Count>
                const FString Tail = Name.Mid(15);
                FString LeftPart, RightPart;
                if (Tail.Split(TEXT("_"), &LeftPart, &RightPart))
                {
                    const int32 StartLive = FCString::Atoi(*LeftPart);
                    const int32 LoadCnt = FCString::Atoi(*RightPart);
                    if (LoadCnt >= 1 && LoadCnt <= 6)
                    {
                        bCachedSupported = true;
                        bCachedSpeed = false;
                        bCachedEmpty = (StartLive == 0);
                        CachedCount = LoadCnt;
                    }
                }
            }
        }
        bActive = bCachedSupported && CachedDuration > 0.1f;
        bSpeedloader = bCachedSpeed;
        bEmpty = bCachedEmpty;
        Count = CachedCount;
        Duration = CachedDuration;
        Time = Seconds;
        MassScale = bHeavyRSH12 ? 1.10f : 1.0f;
    }

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override { Source.Initialize(Context); }

    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        const auto& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        const auto& Ref = Bones.GetReferenceSkeleton();
        for (auto* B : {&Gun, &Crane, &Loader, &RightHand, &LeftHand, &IkHandR, &IkHandL, &TwistR1, &TwistR2, &TwistL1, &TwistL2})
        {
            if (Ref.FindBoneIndex(B->BoneName) != INDEX_NONE) B->Initialize(Bones);
        }
    }

    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override { Source.Update(Context); }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if (!bActive) return;

        const float ScaleCVar = FMath::Clamp(RevolverReloadKinetic::CVarKineticScale.GetValueOnAnyThread(), 0.f, 2.f);
        if (ScaleCVar <= UE_SMALL_NUMBER) return;

        const auto& Bones = Output.Pose.GetBoneContainer();
        if (!Gun.IsValidToEvaluate(Bones) || !RightHand.IsValidToEvaluate(Bones) || !LeftHand.IsValidToEvaluate(Bones))
            return;

        const RevolverReloadKinetic::FSample S = RevolverReloadKinetic::Evaluate(
            Time, Duration, bSpeedloader, bEmpty, Count, MassScale * ScaleCVar);
        if (S.RotDeg.IsNearlyZero(1e-4) && S.ShiftCm.IsNearlyZero(1e-4) && FMath::Abs(S.CraneBounceDeg) < 1e-4f)
            return;

        const auto Component = [&Bones](const FCompactPose& Pose, FCompactPoseBoneIndex Id)
        {
            FTransform X = FTransform::Identity;
            for (; Id.IsValid(); Id = Bones.GetParentBoneIndex(Id)) X = X * Pose[Id];
            return X;
        };

        const auto GunId = Gun.GetCompactPoseIndex(Bones);
        const auto GunParentId = Bones.GetParentBoneIndex(GunId);
        const auto HandRId = RightHand.GetCompactPoseIndex(Bones);
        const auto HandLId = LeftHand.GetCompactPoseIndex(Bones);

        const FTransform OldGunW = Component(Output.Pose, GunId);
        const FTransform OldHandRW = Component(Output.Pose, HandRId);
        const FTransform OldHandLW = Component(Output.Pose, HandLId);

        const bool bPreserveLoaderInHandL = S.LeftCouple < 0.995f && Loader.IsValidToEvaluate(Bones)
            && Output.Pose[Loader.GetCompactPoseIndex(Bones)].GetScale3D().GetAbsMax() > 0.1f;
        FTransform OldLoaderInHandL = FTransform::Identity;
        FVector OldLoaderScale = FVector::OneVector;
        if (bPreserveLoaderInHandL)
        {
            const auto LoaderId = Loader.GetCompactPoseIndex(Bones);
            OldLoaderScale = Output.Pose[LoaderId].GetScale3D();
            OldLoaderInHandL = Component(Output.Pose, LoaderId).GetRelativeTransform(OldHandLW);
        }

        // UE component space for SK_DW715_Manny (mounted at Yaw -90 deg):
        //   +X = shooter LEFT, +Y = FORWARD (muzzle), +Z = UP.
        // Verified cross products: +Pitch(up) = +Rx, +Roll(bank left) = +Ry, +Yaw(muzzle left) = -Rz.
        const FQuat QD = (
            FQuat(FVector::UpVector, FMath::DegreesToRadians(-S.RotDeg.Z)) *
            FQuat(FVector::ForwardVector, FMath::DegreesToRadians(S.RotDeg.X)) *
            FQuat(FVector::RightVector, FMath::DegreesToRadians(S.RotDeg.Y))).GetNormalized();
        const FVector ShiftD = S.ShiftCm;
        const FVector Pivot = FMath::Lerp(OldHandRW.GetLocation(), OldGunW.GetLocation(), 0.28);

        const auto PivotDelta = [&Pivot](const FQuat& Q, const FVector& Shift)
        {
            return FTransform(Q, Pivot + Shift - Q.RotateVector(Pivot));
        };

        const FTransform DeltaGun = PivotDelta(QD, ShiftD);
        const FTransform NewGunW = OldGunW * DeltaGun;
        const FTransform GunParentW = Component(Output.Pose, GunParentId);
        const FTransform NewGunLocal = NewGunW.GetRelativeTransform(GunParentW);
        Output.Pose[GunId].SetTranslation(NewGunLocal.GetTranslation());
        Output.Pose[GunId].SetRotation(NewGunLocal.GetRotation().GetNormalized());

        // Crisp metallic crane open-stop bounce along WPN_Crane's real open hinge axis
        if (FMath::Abs(S.CraneBounceDeg) > 1e-4f && Crane.IsValidToEvaluate(Bones))
        {
            const auto CraneId = Crane.GetCompactPoseIndex(Bones);
            const FQuat RefQ = Bones.GetRefPoseTransform(CraneId).GetRotation();
            FQuat OpenQ = (RefQ.Inverse() * Output.Pose[CraneId].GetRotation()).GetNormalized();
            if (OpenQ.W < 0.) OpenQ *= -1.;
            FVector HingeAxis;
            float OpenRad = 0.f;
            OpenQ.ToAxisAndAngle(HingeAxis, OpenRad);
            if (OpenRad > FMath::DegreesToRadians(25.f) && !HingeAxis.IsNearlyZero())
            {
                const FQuat BounceQ(HingeAxis.GetSafeNormal(), FMath::DegreesToRadians(S.CraneBounceDeg));
                Output.Pose[CraneId].SetRotation((Output.Pose[CraneId].GetRotation() * BounceQ).GetNormalized());
            }
        }

        // Exact 2-Bone Arm IK + subtle clavicle absorption + anchor-preserving forearm twist redistribution
        const auto SolveArm = [&](
            FCompactPoseBoneIndex HandId, const FTransform& TargetHandW, const FVector& ClavFollowShift,
            const FBoneReference& Twist1Ref, const FBoneReference& Twist2Ref, const FBoneReference& IkHandRef)
        {
            const auto LoId = Bones.GetParentBoneIndex(HandId);
            if (!LoId.IsValid()) return;
            const auto UpId = Bones.GetParentBoneIndex(LoId);
            if (!UpId.IsValid()) return;
            const auto ClavId = Bones.GetParentBoneIndex(UpId);
            if (!ClavId.IsValid()) return;

            const FQuat PrevWristLocalQ = Output.Pose[HandId].GetRotation().GetNormalized();
            auto Arm = Component(Output.Pose, UpId);
            auto Fore = Component(Output.Pose, LoId);
            auto Wrist = Component(Output.Pose, HandId);
            const double L1 = FVector::Dist(Arm.GetLocation(), Fore.GetLocation());
            const double L2 = FVector::Dist(Fore.GetLocation(), Wrist.GetLocation());
            if (L1 < 1. || L2 < 1.) return;

            FVector ShShift = ClavFollowShift;
            const FVector Ray = TargetHandW.GetLocation() - (Arm.GetLocation() + ShShift);
            const double MaxReach = (L1 + L2) * 0.992;
            if (Ray.Size() > MaxReach)
            {
                ShShift += Ray.GetSafeNormal() * (Ray.Size() - MaxReach);
            }
            if (!ShShift.IsNearlyZero())
            {
                const auto ClavParentId = Bones.GetParentBoneIndex(ClavId);
                const FTransform ClavParentW = Component(Output.Pose, ClavParentId);
                Output.Pose[ClavId].AddToTranslation(ClavParentW.InverseTransformVector(ShShift));
                Arm.AddToTranslation(ShShift);
                Fore.AddToTranslation(ShShift * 0.5);
                Wrist.AddToTranslation(ShShift);
            }

            const FVector Pole = Fore.GetLocation();
            AnimationCore::SolveTwoBoneIK(Arm, Fore, Wrist, Pole, TargetHandW.GetLocation(), L1, L2, false, 1., 1.);
            Wrist.SetRotation(TargetHandW.GetRotation());

            const FTransform ClavW = Component(Output.Pose, ClavId);
            Output.Pose[UpId] = Arm.GetRelativeTransform(ClavW);
            Output.Pose[LoId] = Fore.GetRelativeTransform(Arm);
            Output.Pose[HandId] = Wrist.GetRelativeTransform(Fore);
            for (const auto Id : {UpId, LoId, HandId}) Output.Pose[Id].NormalizeRotation();

            // Redistribute any IK forearm twist delta cleanly across twist_02 (1/3) & twist_01 (2/3)
            const FVector AxisL = Output.Pose[HandId].GetTranslation().GetSafeNormal();
            if (!AxisL.IsNearlyZero())
            {
                const FQuat DeltaW = (Output.Pose[HandId].GetRotation() * PrevWristLocalQ.Inverse()).GetNormalized();
                FQuat Swing, Twist;
                DeltaW.ToSwingTwist(AxisL, Swing, Twist);
                if (Twist.W < 0.) Twist *= -1.;
                if (Twist2Ref.IsValidToEvaluate(Bones))
                {
                    const auto Id2 = Twist2Ref.GetCompactPoseIndex(Bones);
                    Output.Pose[Id2].SetRotation((FQuat::Slerp(FQuat::Identity, Twist, 1. / 3.) * Output.Pose[Id2].GetRotation()).GetNormalized());
                }
                if (Twist1Ref.IsValidToEvaluate(Bones))
                {
                    const auto Id1 = Twist1Ref.GetCompactPoseIndex(Bones);
                    Output.Pose[Id1].SetRotation((FQuat::Slerp(FQuat::Identity, Twist, 2. / 3.) * Output.Pose[Id1].GetRotation()).GetNormalized());
                }
            }

            if (IkHandRef.IsValidToEvaluate(Bones))
            {
                const auto IkId = IkHandRef.GetCompactPoseIndex(Bones);
                const auto IkParentW = Component(Output.Pose, Bones.GetParentBoneIndex(IkId));
                Output.Pose[IkId] = TargetHandW.GetRelativeTransform(IkParentW);
                Output.Pose[IkId].NormalizeRotation();
            }
        };

        // Right hand: 100% locked to gun (0.000 mm grip slip)
        const FTransform NewHandRW = OldHandRW * DeltaGun;
        SolveArm(HandRId, NewHandRW, ShiftD * 0.22, TwistR1, TwistR2, IkHandR);

        // Left hand: coupled by S.LeftCouple (1.0 during all contact/loading; 0.12 on detached open/close flicks)
        const FQuat QL = FQuat::Slerp(FQuat::Identity, QD, S.LeftCouple).GetNormalized();
        const FVector ShiftL = ShiftD * S.LeftCouple;
        const FTransform NewHandLW = OldHandLW * PivotDelta(QL, ShiftL);
        SolveArm(HandLId, NewHandLW, ShiftL * 0.22, TwistL1, TwistL2, IkHandL);

        // Keep WPN_Loader 100% glued to hand_l during detached stow
        if (bPreserveLoaderInHandL)
        {
            const auto LoaderId = Loader.GetCompactPoseIndex(Bones);
            const FTransform NewLoaderW = OldLoaderInHandL * NewHandLW;
            FTransform NewLoaderLocal = NewLoaderW.GetRelativeTransform(NewGunW);
            NewLoaderLocal.SetScale3D(OldLoaderScale);
            Output.Pose[LoaderId] = NewLoaderLocal;
            Output.Pose[LoaderId].NormalizeRotation();
        }
    }
};
