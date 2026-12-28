#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/BoneReference.h"
#include "BonePose.h"
#include "M24WeaponAssets.h"
#include "M24MW19Assets.h"
#include "PKMLowpolyWeaponAssets.h"
#include "LMG201WeaponAssets.h"
#include "M249ReloadTiming.h"
#include "M249SideMagazine.h"
#include "SVDMW19Assets.h"
#include "SVCHWeaponAssets.h"
#include "SVCHMW19Assets.h"
#include "FPSGunplayAnimInstance.h"

// Stabilizes bipod-mounted M24 firing bolt cycles and mounted reloads across
// M24, PKM, LMG201 (mag/drum/cloth), and M249 (box/side-mag), distinguishing
// tactical vs empty charging phases. Pivots reload motion around the bipod
// hinge so feet stay planted on cover while keeping every hand-to-gun/bolt/
// cover/mag/box contact exact via rigid transport + native-length 2-bone IK.
struct FM24BipodBoltStabilizeNode : FAnimNode_Base
{
    FPoseLink Source, Reference;
    float Alpha = 0.f;
    float SourceTime = 0.f;
    EBipodStabilizeMode Mode = EBipodStabilizeMode::None;
    float BipodHingeForwardCM = 45.f;

    FBoneReference WeaponRoot, RearSight, FrontSight;
    FBoneReference IkHandGun;

    struct FArmChain
    {
        FBoneReference Clavicle, Upper, Lower, Hand;
        FBoneReference UpperTwist01, UpperTwist02;
        FBoneReference LowerTwist01, LowerTwist02;
        FBoneReference IkHand;
        FVector RestLowerAxis = FVector::ForwardVector;
        FQuat RestLowerToHand = FQuat::Identity;
        bool bValid = false;
    };
    FArmChain Arms[2];

    TArray<FTransform> SourceSpace, ReferenceSpace, WriteSpace;

    FM24BipodBoltStabilizeNode()
    {
        WeaponRoot.BoneName = TEXT("WPN_root");
        RearSight.BoneName = TEXT("WPN_RearSight");
        FrontSight.BoneName = TEXT("WPN_FrontSight");
        IkHandGun.BoneName = TEXT("ik_hand_gun");
        static const TCHAR* Sides[2] = { TEXT("l"), TEXT("r") };
        for (int32 S = 0; S < 2; ++S)
        {
            const TCHAR* Tag = Sides[S];
            Arms[S].Clavicle.BoneName = *FString::Printf(TEXT("clavicle_%s"), Tag);
            Arms[S].Upper.BoneName = *FString::Printf(TEXT("upperarm_%s"), Tag);
            Arms[S].Lower.BoneName = *FString::Printf(TEXT("lowerarm_%s"), Tag);
            Arms[S].Hand.BoneName = *FString::Printf(TEXT("hand_%s"), Tag);
            Arms[S].UpperTwist01.BoneName = *FString::Printf(TEXT("upperarm_twist_01_%s"), Tag);
            Arms[S].UpperTwist02.BoneName = *FString::Printf(TEXT("upperarm_twist_02_%s"), Tag);
            Arms[S].LowerTwist01.BoneName = *FString::Printf(TEXT("lowerarm_twist_01_%s"), Tag);
            Arms[S].LowerTwist02.BoneName = *FString::Printf(TEXT("lowerarm_twist_02_%s"), Tag);
            Arms[S].IkHand.BoneName = *FString::Printf(TEXT("ik_hand_%s"), Tag);
        }
    }

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
    {
        Source.Initialize(Context);
        Reference.Initialize(Context);
    }

    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        Reference.CacheBones(Context);
        const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        WeaponRoot.Initialize(Bones);
        RearSight.Initialize(Bones);
        FrontSight.Initialize(Bones);
        IkHandGun.Initialize(Bones);

        const FReferenceSkeleton& RefSkel = Bones.GetReferenceSkeleton();
        const TArray<FTransform>& RefLocal = RefSkel.GetRefBonePose();
        const auto RefComponent = [&](int32 BoneIndex) -> FTransform
        {
            FTransform Out = FTransform::Identity;
            for (int32 I = BoneIndex; I != INDEX_NONE; I = RefSkel.GetParentIndex(I))
                Out = Out * RefLocal[I];
            return Out;
        };

        for (int32 S = 0; S < 2; ++S)
        {
            FArmChain& A = Arms[S];
            A.Clavicle.Initialize(Bones);
            A.Upper.Initialize(Bones);
            A.Lower.Initialize(Bones);
            A.Hand.Initialize(Bones);
            A.UpperTwist01.Initialize(Bones);
            A.UpperTwist02.Initialize(Bones);
            A.LowerTwist01.Initialize(Bones);
            A.LowerTwist02.Initialize(Bones);
            A.IkHand.Initialize(Bones);
            A.bValid = A.Upper.IsValidToEvaluate(Bones) && A.Lower.IsValidToEvaluate(Bones) && A.Hand.IsValidToEvaluate(Bones);
            if (A.bValid)
            {
                const int32 LowerIdx = RefSkel.FindBoneIndex(A.Lower.BoneName);
                const int32 HandIdx = RefSkel.FindBoneIndex(A.Hand.BoneName);
                if (LowerIdx != INDEX_NONE && HandIdx != INDEX_NONE)
                {
                    const FTransform RL = RefComponent(LowerIdx);
                    const FTransform RH = RefComponent(HandIdx);
                    const FVector ForeWorld = (RH.GetTranslation() - RL.GetTranslation()).GetSafeNormal();
                    A.RestLowerAxis = RL.GetRotation().UnrotateVector(ForeWorld).GetSafeNormal();
                    A.RestLowerToHand = RL.GetRotation().Inverse() * RH.GetRotation();
                }
            }
        }
    }

    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
    {
        Source.Update(Context);
        // Reference links to AimBlend (already updated by ActionBlend.A) or AimProfile;
        // only update when active and safe, matching ArmIdleHandoff's convention.
        if (Alpha > UE_SMALL_NUMBER && Mode != EBipodStabilizeMode::None)
            Reference.Update(Context);
    }

    static FQuat BuildBasisQuat(const FVector& XAxis, const FVector& ZHint)
    {
        const FVector X = XAxis.GetSafeNormal();
        FVector Z = (ZHint - X * FVector::DotProduct(ZHint, X)).GetSafeNormal();
        if (Z.IsNearlyZero()) Z = FVector::UpVector;
        const FVector Y = FVector::CrossProduct(Z, X).GetSafeNormal();
        Z = FVector::CrossProduct(X, Y).GetSafeNormal();
        FMatrix M = FMatrix::Identity;
        M.SetAxes(&X, &Y, &Z);
        return FQuat(M);
    }

    static float TwistAngleAroundAxis(const FQuat& QIn, const FVector& Axis)
    {
        FQuat Q = QIn.GetNormalized();
        if (Q.W < 0.0) Q = -Q;
        const double Proj = FVector::DotProduct(FVector(Q.X, Q.Y, Q.Z), Axis);
        return float(2.0 * FMath::Atan2(Proj, Q.W));
    }

    static float TremorWave(float Time, float Contact, float Duration, float FreqHz)
    {
        const float Age = Time - Contact;
        if (Age <= 0.f || Age >= Duration) return 0.f;
        const float U = Age / Duration;
        const float Env = FMath::SmoothStep(0.f, .12f, U) * (1.f - FMath::SmoothStep(.72f, 1.f, U)) * FMath::Exp(-5.2f * U);
        return FMath::Sin(2.f * PI * FreqHz * Age) * Env;
    }

    void SolveArm(const FArmChain& Chain, const FBoneContainer& Bones, FCompactPose& Pose,
        const FTransform& SrcGun, const FTransform& StableGun, float Weight, bool bReloadMode, float OneCM)
    {
        if (!Chain.bValid) return;

        const FCompactPoseBoneIndex IdxUpper = Chain.Upper.GetCompactPoseIndex(Bones);
        const FCompactPoseBoneIndex IdxLower = Chain.Lower.GetCompactPoseIndex(Bones);
        const FCompactPoseBoneIndex IdxHand = Chain.Hand.GetCompactPoseIndex(Bones);

        // 1. Carry the hand rigidly in WPN_root space so grip, forend, cover, box,
        //    magazine, and bolt/charging-handle contacts stay 0.000 mm exact.
        const FTransform SrcHandCS = SourceSpace[IdxHand.GetInt()];
        const FTransform TargetHandCS = SrcHandCS.GetRelativeTransform(SrcGun) * StableGun;
        const FVector H = TargetHandCS.GetTranslation();

        const FTransform SrcUpperCS = SourceSpace[IdxUpper.GetInt()];
        const FTransform SrcLowerCS = SourceSpace[IdxLower.GetInt()];
        const FVector SrcU = SrcLowerCS.GetTranslation() - SrcUpperCS.GetTranslation();
        const FVector SrcL = SrcHandCS.GetTranslation() - SrcLowerCS.GetTranslation();
        const FVector RefU = ReferenceSpace[IdxLower.GetInt()].GetTranslation() - ReferenceSpace[IdxUpper.GetInt()].GetTranslation();
        const FVector RefL = ReferenceSpace[IdxHand.GetInt()].GetTranslation() - ReferenceSpace[IdxLower.GetInt()].GetTranslation();
        const float LenA = float((bReloadMode && !RefU.IsNearlyZero() ? RefU : SrcU).Size());
        const float LenB = float((bReloadMode && !RefL.IsNearlyZero() ? RefL : SrcL).Size());
        if (LenA < UE_SMALL_NUMBER || LenB < UE_SMALL_NUMBER) return;
        const float ArmTotal = LenA + LenB;

        // 2. Shoulder / clavicle anchoring:
        //    - BoltCycle (M24 firing): anchor fully to reference ADS shoulder.
        //    - Reload modes: retain 80% of authored clavicle protraction so reaching
        //      for PKM/M249 top covers, boxes, drums, and charging handles stays natural,
        //      and relax smoothly toward SourceSpace + mild scapula reach if needed so
        //      the arm never overextends or detaches from the weapon.
        float ClavAnchor = bReloadMode ? Weight * .20f : Weight;
        FTransform UpperGoalCS;
        UpperGoalCS.Blend(SrcUpperCS, ReferenceSpace[IdxUpper.GetInt()], ClavAnchor);
        FVector S = UpperGoalCS.GetTranslation();

        if (bReloadMode)
        {
            const float SoftReach = ArmTotal * .94f;
            const float SafeReach = ArmTotal * .975f;
            const float RawDist = float((H - S).Size());
            if (RawDist > SoftReach)
            {
                const float SrcDist = float((H - SrcUpperCS.GetTranslation()).Size());
                if (SrcDist < RawDist)
                {
                    const float Relax = FMath::Clamp((RawDist - SoftReach) / FMath::Max(UE_SMALL_NUMBER, RawDist - SrcDist), 0.f, 1.f);
                    ClavAnchor *= (1.f - Relax);
                    UpperGoalCS.Blend(SrcUpperCS, ReferenceSpace[IdxUpper.GetInt()], ClavAnchor);
                    S = UpperGoalCS.GetTranslation();
                }
                const FVector Rem = H - S;
                const float RemDist = float(Rem.Size());
                if (RemDist > SafeReach)
                {
                    const float Protract = FMath::Min(RemDist - SafeReach, 9.5f * OneCM);
                    S += Rem.GetSafeNormal() * Protract;
                }
            }
        }

        if (Chain.Clavicle.IsValidToEvaluate(Bones))
        {
            const FCompactPoseBoneIndex IdxClav = Chain.Clavicle.GetCompactPoseIndex(Bones);
            FTransform ClavGoal;
            ClavGoal.Blend(SourceSpace[IdxClav.GetInt()], ReferenceSpace[IdxClav.GetInt()], ClavAnchor);
            ClavGoal.NormalizeRotation();
            // Carry any scapula protraction delta into the clavicle translation so the shoulder mesh stays seamless.
            const FVector ShoulderShift = S - UpperGoalCS.GetTranslation();
            if (!ShoulderShift.IsNearlyZero())
                ClavGoal.AddToTranslation(ShoulderShift);
            WriteSpace[IdxClav.GetInt()] = ClavGoal;
            const FCompactPoseBoneIndex ClavParent = Bones.GetParentBoneIndex(IdxClav);
            Pose[IdxClav] = ClavParent.IsValid() ? ClavGoal.GetRelativeTransform(WriteSpace[ClavParent.GetInt()]) : ClavGoal;
            Pose[IdxClav].NormalizeRotation();
        }

        // 3. Exact native-length 2-bone arm IK using the gun-transported elbow hinge plane.
        const FVector Delta = H - S;
        const float MaxReach = ArmTotal * .995f;
        const float MinReach = FMath::Max(FMath::Abs(LenA - LenB) + ArmTotal * .005f, ArmTotal * .05f);
        const float Dist = FMath::Clamp(float(Delta.Size()), MinReach, MaxReach);
        const FVector Dir = Delta.GetSafeNormal();
        if (Dir.IsNearlyZero()) return;

        const float Along = (LenA * LenA - LenB * LenB + Dist * Dist) / (2.f * Dist);
        const FVector Center = S + Dir * Along;
        const FVector PoleHint = (SrcLowerCS.GetRelativeTransform(SrcGun) * StableGun).GetTranslation();
        FVector Pole = PoleHint - Center;
        Pole = (Pole - Dir * FVector::DotProduct(Pole, Dir)).GetSafeNormal();
        if (Pole.IsNearlyZero())
        {
            Pole = (SrcLowerCS.GetTranslation() - SrcUpperCS.GetTranslation());
            Pole = (Pole - Dir * FVector::DotProduct(Pole, Dir)).GetSafeNormal();
        }
        const float Radius = FMath::Sqrt(FMath::Max(0.f, LenA * LenA - Along * Along));
        const FVector E = Center + Pole * Radius;

        const FVector U = E - S;
        const FVector L = H - E;
        const FVector N = FVector::CrossProduct(U, L).GetSafeNormal();
        const FVector N0 = FVector::CrossProduct(SrcU, SrcL).GetSafeNormal();
        if (N.IsNearlyZero() || N0.IsNearlyZero()) return;

        const FQuat RotU = BuildBasisQuat(U, N) * BuildBasisQuat(SrcU, N0).Inverse();
        const FQuat RotL = BuildBasisQuat(L, N) * BuildBasisQuat(SrcL, N0).Inverse();
        const FTransform NewUpperCS((RotU * SrcUpperCS.GetRotation()).GetNormalized(), S, SrcUpperCS.GetScale3D());
        const FTransform NewLowerCS((RotL * SrcLowerCS.GetRotation()).GetNormalized(), E, SrcLowerCS.GetScale3D());

        // Write upperarm, lowerarm, hand in parent-local space (fingers stay untouched in hand-local space!).
        WriteSpace[IdxUpper.GetInt()] = NewUpperCS;
        WriteSpace[IdxLower.GetInt()] = NewLowerCS;
        WriteSpace[IdxHand.GetInt()] = TargetHandCS;

        const FCompactPoseBoneIndex UpperParent = Bones.GetParentBoneIndex(IdxUpper);
        Pose[IdxUpper] = UpperParent.IsValid() ? NewUpperCS.GetRelativeTransform(WriteSpace[UpperParent.GetInt()]) : NewUpperCS;
        Pose[IdxUpper].NormalizeRotation();

        Pose[IdxLower] = NewLowerCS.GetRelativeTransform(NewUpperCS);
        Pose[IdxLower].NormalizeRotation();

        Pose[IdxHand] = TargetHandCS.GetRelativeTransform(NewLowerCS);
        Pose[IdxHand].NormalizeRotation();

        // 4. Preserve exact forearm twist distribution via branch-cut-free delta roll on Source twists.
        const FQuat SrcRelH = SrcLowerCS.GetRotation().Inverse() * SrcHandCS.GetRotation();
        const FQuat NewRelH = NewLowerCS.GetRotation().Inverse() * TargetHandCS.GetRotation();
        const FQuat DeltaRel = NewRelH * SrcRelH.Inverse();
        const float DeltaRoll = TwistAngleAroundAxis(DeltaRel, Chain.RestLowerAxis);

        const auto ApplyForearmTwist = [&](const FBoneReference& TwistRef, float Share)
        {
            if (!TwistRef.IsValidToEvaluate(Bones)) return;
            const FCompactPoseBoneIndex IdxT = TwistRef.GetCompactPoseIndex(Bones);
            const FTransform SrcLocal = Pose[IdxT];
            const FQuat TwistRot(Chain.RestLowerAxis, DeltaRoll * Share);
            FTransform NewLocal = SrcLocal;
            NewLocal.SetRotation((TwistRot * SrcLocal.GetRotation()).GetNormalized());
            Pose[IdxT] = NewLocal;
            const FCompactPoseBoneIndex ParentT = Bones.GetParentBoneIndex(IdxT);
            WriteSpace[IdxT.GetInt()] = ParentT.IsValid() ? NewLocal * WriteSpace[ParentT.GetInt()] : NewLocal;
        };
        ApplyForearmTwist(Chain.LowerTwist01, 1.f);
        ApplyForearmTwist(Chain.LowerTwist02, .5f);

        // 5. Carry IK hand target alongside the stabilized hand.
        if (Chain.IkHand.IsValidToEvaluate(Bones))
        {
            const FCompactPoseBoneIndex IdxIk = Chain.IkHand.GetCompactPoseIndex(Bones);
            const FTransform NewIkCS = SourceSpace[IdxIk.GetInt()].GetRelativeTransform(SrcGun) * StableGun;
            WriteSpace[IdxIk.GetInt()] = NewIkCS;
            const FCompactPoseBoneIndex IkParent = Bones.GetParentBoneIndex(IdxIk);
            Pose[IdxIk] = IkParent.IsValid() ? NewIkCS.GetRelativeTransform(WriteSpace[IkParent.GetInt()]) : NewIkCS;
            Pose[IdxIk].NormalizeRotation();
        }
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        const float W = FMath::Clamp(Alpha, 0.f, 1.f);
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        if (W <= UE_SMALL_NUMBER || Mode == EBipodStabilizeMode::None || !WeaponRoot.IsValidToEvaluate(Bones)) return;

        FPoseContext RefPose(Output);
        Reference.Evaluate(RefPose);

        FCompactPose& Pose = Output.Pose;
        const int32 Num = Pose.GetNumBones();
        if (Num <= 0) return;

        SourceSpace.SetNumUninitialized(Num);
        ReferenceSpace.SetNumUninitialized(Num);
        for (int32 I = 0; I < Num; ++I)
        {
            const FCompactPoseBoneIndex B(I);
            const FCompactPoseBoneIndex P = Bones.GetParentBoneIndex(B);
            SourceSpace[I] = P.IsValid() ? Pose[B] * SourceSpace[P.GetInt()] : Pose[B];
            ReferenceSpace[I] = P.IsValid() ? RefPose.Pose[B] * ReferenceSpace[P.GetInt()] : RefPose.Pose[B];
        }
        WriteSpace = SourceSpace;

        const FCompactPoseBoneIndex IdxGun = WeaponRoot.GetCompactPoseIndex(Bones);
        const FTransform& SrcGun = SourceSpace[IdxGun.GetInt()];
        const FTransform& RefGun = ReferenceSpace[IdxGun.GetInt()];

        // Scale-invariant cm unit: metre rigs have humerus ~0.278; cm rigs have ~27.8.
        float OneCM = 0.01f;
        if (Arms[0].bValid)
        {
            const double RefUpperLen = (ReferenceSpace[Arms[0].Lower.GetCompactPoseIndex(Bones).GetInt()].GetTranslation()
                - ReferenceSpace[Arms[0].Upper.GetCompactPoseIndex(Bones).GetInt()].GetTranslation()).Size();
            if (RefUpperLen > 5.0) OneCM = 1.f;
        }

        // Build clean weapon-local orthonormal basis (Fwd along barrel, Right, Up).
        FVector Fwd = -FVector::RightVector;
        if (FrontSight.IsValidToEvaluate(Bones) && RearSight.IsValidToEvaluate(Bones))
        {
            const FVector SightDir = (ReferenceSpace[FrontSight.GetCompactPoseIndex(Bones).GetInt()].GetTranslation()
                - ReferenceSpace[RearSight.GetCompactPoseIndex(Bones).GetInt()].GetTranslation()).GetSafeNormal();
            if (!SightDir.IsNearlyZero()) Fwd = SightDir;
        }
        FVector Up = FVector::UpVector;
        if (Mode == EBipodStabilizeMode::M24Bolt || Mode == EBipodStabilizeMode::M24Reload || Mode == EBipodStabilizeMode::M24ReloadEmpty)
            Up = RefGun.TransformVectorNoScale(M24WeaponAssets::SightUp).GetSafeNormal();
        else if (Mode == EBipodStabilizeMode::M249BoxReload || Mode == EBipodStabilizeMode::M249BoxReloadEmpty
            || Mode == EBipodStabilizeMode::M249SideReload || Mode == EBipodStabilizeMode::M249SideReloadEmpty)
            Up = RefGun.TransformVectorNoScale(M249WeaponAssets::SightUp).GetSafeNormal();
        else if (Mode == EBipodStabilizeMode::SVCHReload || Mode == EBipodStabilizeMode::SVCHReloadEmpty)
            Up = RefGun.TransformVectorNoScale(SVCHWeaponAssets::SightUp).GetSafeNormal();
        if (Up.IsNearlyZero()) Up = FVector::UpVector;
        FVector Right = FVector::CrossProduct(Up, Fwd).GetSafeNormal();
        if (Right.IsNearlyZero()) Right = FVector::ForwardVector;
        Up = FVector::CrossProduct(Fwd, Right).GetSafeNormal();

        const bool bReloadMode = (Mode != EBipodStabilizeMode::M24Bolt);
        float KeepPos = .06f;
        float KeepRot = .16f;
        float ShiftFwd = 0.f, ShiftRight = 0.f, ShiftUp = 0.f;
        float PitchDeg = 0.f, RollDeg = 0.f;

        const auto AddImpulse = [&](float Contact, float Dur, float Freq,
            float FwdCm, float RightCm, float UpCm, float Pitch, float Roll)
        {
            const float Wave = TremorWave(SourceTime, Contact, Dur, Freq);
            ShiftFwd += FwdCm * OneCM * Wave;
            ShiftRight += RightCm * OneCM * Wave;
            ShiftUp += UpCm * OneCM * Wave;
            PitchDeg += Pitch * Wave;
            RollDeg += Roll * Wave;
        };

        switch (Mode)
        {
        case EBipodStabilizeMode::M24Bolt:
        {
            // MW19 SP-R 208 shot recoil window (0.00..0.38 s) -> tight bolt-cycle window (0.45..1.77 s).
            const float BoltPhase = FMath::SmoothStep(.34f, .46f, SourceTime);
            KeepPos = FMath::Lerp(.28f, .035f, BoltPhase);
            KeepRot = FMath::Lerp(.28f, .045f, BoltPhase);
            AddImpulse(M24MW19Assets::FireBoltLift, .15f, 28.f, 0.f, .03f, .05f, .10f, -.22f);
            AddImpulse(M24MW19Assets::FireBoltPull, .16f, 26.f, -.14f, 0.f, 0.f, .14f, .12f);
            AddImpulse(M24MW19Assets::FireBoltEject, .14f, 30.f, -.08f, 0.f, 0.f, .08f, 0.f);
            AddImpulse(M24MW19Assets::FireBoltPush, .14f, 24.f, .10f, 0.f, 0.f, -.08f, -.08f);
            AddImpulse(M24MW19Assets::FireBoltClosed, .18f, 32.f, .04f, -.04f, -.08f, -.18f, .26f);
            break;
        }
        case EBipodStabilizeMode::M24Reload:
        {
            KeepPos = .06f;
            KeepRot = .15f;
            AddImpulse(0.65f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(M24MW19Assets::ReloadInsert - .12f, .14f, 24.f, .04f, 0.f, .08f, .16f, -.10f);
            AddImpulse(M24MW19Assets::ReloadInsert, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            break;
        }
        case EBipodStabilizeMode::M24ReloadEmpty:
        {
            // Phase 1 (0..2.65 s): gentle mounted open-bolt & mag exchange.
            // Phase 2 (2.80..3.93 s): tighten to exact M24 bolt-close stability.
            const float BoltPhase = FMath::SmoothStep(2.65f, 2.95f, SourceTime);
            KeepPos = FMath::Lerp(.05f, .015f, BoltPhase);
            KeepRot = FMath::Lerp(.15f, .045f, BoltPhase);
            AddImpulse(M24MW19Assets::ReloadEmptyOpenEject, .16f, 26.f, -.12f, 0.f, 0.f, .12f, .12f);
            AddImpulse(1.20f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(M24MW19Assets::ReloadEmptyInsert, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            AddImpulse(M24MW19Assets::ReloadEmptyReady - .14f, .14f, 24.f, .10f, 0.f, 0.f, -.08f, -.08f);
            AddImpulse(M24MW19Assets::ReloadEmptyReady, .18f, 32.f, .04f, -.04f, -.08f, -.18f, .26f);
            break;
        }
        case EBipodStabilizeMode::PKMReload:
        {
            const float Shift = PKMLowpolyWeaponAssets::PKMHybridReloadShift;
            KeepPos = .06f;
            KeepRot = .24f;
            AddImpulse(0.50f, .15f, 26.f, -.12f, .03f, 0.f, .14f, .14f);  // MW19 start bolt pull
            AddImpulse(0.92f, .18f, 30.f, .12f, -.03f, -.04f, -.18f, -.12f); // MW19 start bolt push
            AddImpulse(Shift + .65f, .18f, 22.f, 0.f, 0.f, .08f, .18f, -.10f);  // CoverOpen
            AddImpulse(Shift + 1.65f, .15f, 20.f, 0.f, .04f, .05f, .10f, .10f); // BeltLift
            AddImpulse(Shift + 2.60f, .18f, 20.f, 0.f, 0.f, -.08f, -.14f, .12f); // BoxOut
            AddImpulse(Shift + 4.35f, .20f, 24.f, .04f, 0.f, .12f, .22f, -.14f); // BoxInsert
            AddImpulse(Shift + 5.10f, .16f, 24.f, 0.f, -.04f, -.06f, -.12f, .10f); // BeltSeat
            AddImpulse(Shift + 5.72f, .22f, 28.f, .04f, 0.f, -.14f, -.32f, .16f); // CoverClose slam
            AddImpulse(7.12f, .15f, 26.f, -.12f, .03f, 0.f, .14f, .14f);  // MW19 end bolt pull
            AddImpulse(7.58f, .20f, 32.f, .14f, -.03f, -.06f, -.22f, -.16f); // MW19 end bolt close
            break;
        }
        case EBipodStabilizeMode::M249BoxReload:
        {
            KeepPos = .06f;
            KeepRot = .24f;
            AddImpulse(0.52f, .18f, 22.f, 0.f, 0.f, .08f, .18f, -.10f);  // MW19 CoverOpen
            AddImpulse(1.23f, .18f, 20.f, 0.f, 0.f, -.08f, -.14f, .12f); // MW19 BoxOut
            AddImpulse(2.67f, .20f, 24.f, .04f, 0.f, .12f, .22f, -.14f); // MW19 BoxInsert
            AddImpulse(3.57f, .16f, 24.f, 0.f, -.04f, -.06f, -.12f, .10f); // MW19 BeltSeat
            AddImpulse(4.62f, .22f, 28.f, .04f, 0.f, -.14f, -.32f, .16f); // MW19 CoverClose slam
            break;
        }
        case EBipodStabilizeMode::PKMReloadEmpty:
        {
            const float Shift = PKMLowpolyWeaponAssets::PKMHybridReloadShift;
            const float ChargePhase = FMath::SmoothStep(Shift + 4.85f, Shift + 5.10f, SourceTime);
            KeepPos = FMath::Lerp(.06f, .04f, ChargePhase);
            KeepRot = FMath::Lerp(.24f, .10f, ChargePhase);
            AddImpulse(0.47f, .15f, 26.f, -.12f, .03f, 0.f, .14f, .14f);
            AddImpulse(0.92f, .18f, 30.f, .12f, -.03f, -.04f, -.18f, -.12f);
            AddImpulse(Shift + .65f, .18f, 22.f, 0.f, 0.f, .08f, .18f, -.10f); // CoverOpen
            AddImpulse(Shift + PKMLowpolyWeaponAssets::ReloadEventTime(2.60f, true), .18f, 20.f, 0.f, 0.f, -.08f, -.14f, .12f);
            AddImpulse(Shift + PKMLowpolyWeaponAssets::ReloadEventTime(4.35f, true), .20f, 24.f, .04f, 0.f, .12f, .22f, -.14f);
            AddImpulse(Shift + PKMLowpolyWeaponAssets::ReloadEventTime(5.10f, true), .16f, 24.f, 0.f, -.04f, -.06f, -.12f, .10f);
            AddImpulse(Shift + PKMLowpolyWeaponAssets::ReloadEventTime(5.72f, true), .22f, 28.f, .04f, 0.f, -.14f, -.32f, .16f);
            AddImpulse(6.22f, .15f, 26.f, -.12f, .03f, 0.f, .14f, .14f);
            AddImpulse(6.38f, .16f, 30.f, -.16f, 0.f, -.04f, .20f, .18f);
            AddImpulse(6.50f, .14f, 24.f, .10f, 0.f, 0.f, -.10f, -.10f);
            AddImpulse(6.68f, .20f, 32.f, .14f, -.03f, -.06f, -.22f, -.16f);
            break;
        }
        case EBipodStabilizeMode::M249BoxReloadEmpty:
        {
            const float ChargePhase = FMath::SmoothStep(0.60f, 0.85f, SourceTime) * (1.f - FMath::SmoothStep(1.25f, 1.50f, SourceTime));
            KeepPos = FMath::Lerp(.06f, .04f, ChargePhase);
            KeepRot = FMath::Lerp(.24f, .10f, ChargePhase);
            AddImpulse(0.85f, .15f, 26.f, -.12f, .03f, 0.f, .14f, .14f);  // MW19 open-bolt pull
            AddImpulse(1.15f, .18f, 30.f, .12f, -.03f, -.04f, -.18f, -.12f); // MW19 charge push
            AddImpulse(2.35f, .18f, 22.f, 0.f, 0.f, .08f, .18f, -.10f);  // MW19 CoverOpen
            AddImpulse(3.70f, .18f, 20.f, 0.f, 0.f, -.08f, -.14f, .12f); // MW19 BoxOut
            AddImpulse(5.27f, .20f, 24.f, .04f, 0.f, .12f, .22f, -.14f); // MW19 BoxInsert
            AddImpulse(6.10f, .16f, 24.f, 0.f, -.04f, -.06f, -.12f, .10f); // MW19 BeltSeat
            AddImpulse(7.22f, .22f, 28.f, .04f, 0.f, -.14f, -.32f, .16f); // MW19 CoverClose slam
            break;
        }
        case EBipodStabilizeMode::M249SideReload:
        {
            KeepPos = .06f;
            KeepRot = .22f;
            AddImpulse(M249SideMagazine::Out, .16f, 22.f, 0.f, -.05f, -.05f, -.12f, -.14f);
            AddImpulse(M249SideMagazine::Insert, .18f, 28.f, .04f, .08f, .08f, .20f, .18f);
            break;
        }
        case EBipodStabilizeMode::M249SideReloadEmpty:
        {
            const float ChargePhase = FMath::SmoothStep(2.50f, 2.75f, SourceTime);
            KeepPos = FMath::Lerp(.06f, .04f, ChargePhase);
            KeepRot = FMath::Lerp(.22f, .10f, ChargePhase);
            AddImpulse(M249SideMagazine::Out, .16f, 22.f, 0.f, -.05f, -.05f, -.12f, -.14f);
            AddImpulse(M249SideMagazine::EmptyInsert, .18f, 28.f, .04f, .08f, .08f, .20f, .18f);
            AddImpulse(M249SideMagazine::ChargePull, .15f, 26.f, -.12f, .03f, 0.f, .14f, .14f);
            AddImpulse(M249SideMagazine::ChargeRear, .16f, 30.f, -.16f, 0.f, -.04f, .20f, .18f);
            AddImpulse(M249SideMagazine::ChargePush, .14f, 24.f, .10f, 0.f, 0.f, -.10f, -.10f);
            AddImpulse(M249SideMagazine::ChargeClosed, .20f, 32.f, .14f, -.03f, -.06f, -.22f, -.16f);
            break;
        }
        case EBipodStabilizeMode::LMG201MagReload:
        {
            // Reduces 50.3 deg freehand cant to a natural ~8 deg bipod-hinge tilt.
            KeepPos = .035f;
            KeepRot = .16f;
            AddImpulse(52.f / 120.f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(195.f / 120.f, .15f, 24.f, .04f, 0.f, .08f, .16f, -.10f);
            AddImpulse(220.f / 120.f, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            break;
        }
        case EBipodStabilizeMode::LMG201MagReloadEmpty:
        {
            const float ChargePhase = FMath::SmoothStep(2.08f, 2.30f, SourceTime);
            KeepPos = FMath::Lerp(.035f, .025f, ChargePhase);
            KeepRot = FMath::Lerp(.16f, .08f, ChargePhase);
            AddImpulse(52.f / 120.f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(195.f / 120.f, .15f, 24.f, .04f, 0.f, .08f, .16f, -.10f);
            AddImpulse(220.f / 120.f, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            AddImpulse(270.f / 120.f, .18f, 26.f, -.14f, .03f, 0.f, .18f, .16f); // ChargePull
            AddImpulse(350.f / 120.f, .20f, 32.f, .14f, -.03f, -.06f, -.24f, -.16f); // ChargeRelease
            break;
        }
        case EBipodStabilizeMode::LMG201ClothReload:
        case EBipodStabilizeMode::LMG201ClothReloadEmpty:
        {
            const bool bEmpty = (Mode == EBipodStabilizeMode::LMG201ClothReloadEmpty);
            KeepPos = .06f;
            KeepRot = .25f;
            AddImpulse(LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothCoverOpen, bEmpty), .18f, 22.f, 0.f, 0.f, .08f, .18f, -.10f);
            if (!bEmpty)
                AddImpulse(LMG201WeaponAssets::ClothTrayPull, .15f, 20.f, 0.f, .04f, .05f, .10f, .10f);
            AddImpulse(LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothBoxOut, bEmpty), .18f, 20.f, 0.f, 0.f, -.08f, -.14f, .12f);
            AddImpulse(LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothBoxSeat, bEmpty), .20f, 24.f, .04f, 0.f, .12f, .22f, -.14f);
            AddImpulse(LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothBeltSeat, bEmpty), .16f, 24.f, 0.f, -.04f, -.06f, -.12f, .10f);
            AddImpulse(LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothCoverClose, bEmpty), .22f, 28.f, .04f, 0.f, -.14f, -.32f, .16f);
            break;
        }
        case EBipodStabilizeMode::SVDReload:
        {
            KeepPos = .05f;
            KeepRot = .16f;
            AddImpulse(0.50f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(SVDMW19Assets::ReloadInsert, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            break;
        }
        case EBipodStabilizeMode::SVDReloadEmpty:
        {
            const float ChargePhase = FMath::SmoothStep(SVDMW19Assets::ReloadEmptyCycleBegin - .15f, SVDMW19Assets::ReloadEmptyCycleBegin + .10f, SourceTime);
            KeepPos = FMath::Lerp(.05f, .025f, ChargePhase);
            KeepRot = FMath::Lerp(.16f, .08f, ChargePhase);
            AddImpulse(0.80f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(SVDMW19Assets::ReloadEmptyInsert, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            AddImpulse(SVDMW19Assets::ReloadEmptyCycleBegin, .16f, 26.f, -.14f, .03f, 0.f, .18f, .16f);
            AddImpulse(SVDMW19Assets::ReloadEmptyReady, .20f, 32.f, .14f, -.03f, -.06f, -.24f, -.16f);
            break;
        }
        case EBipodStabilizeMode::SVCHReload:
        {
            KeepPos = .05f;
            KeepRot = .16f;
            AddImpulse(0.63f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(SVCHMW19Assets::ReloadInsert, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            break;
        }
        case EBipodStabilizeMode::SVCHReloadEmpty:
        {
            const float ChargePhase = FMath::SmoothStep(SVCHMW19Assets::ReloadEmptyCycleBegin - .12f, SVCHMW19Assets::ReloadEmptyCycleBegin + .10f, SourceTime);
            KeepPos = FMath::Lerp(.05f, .025f, ChargePhase);
            KeepRot = FMath::Lerp(.16f, .08f, ChargePhase);
            AddImpulse(0.36f, .16f, 22.f, 0.f, 0.f, -.06f, -.14f, .12f);
            AddImpulse(SVCHMW19Assets::ReloadEmptyInsert, .18f, 28.f, .04f, 0.f, .12f, .24f, -.14f);
            AddImpulse(SVCHMW19Assets::ReloadEmptyReady, .18f, 30.f, .10f, -.03f, -.06f, -.20f, -.14f);
            break;
        }
        default:
            return;
        }

        FQuat DeltaRot = (SrcGun.GetRotation() * RefGun.GetRotation().Inverse()).GetNormalized();
        if (DeltaRot.W < 0.0) DeltaRot = -DeltaRot;
        FQuat GoalRot = (FQuat::Slerp(FQuat::Identity, DeltaRot, KeepRot) * RefGun.GetRotation()).GetNormalized();

        FVector GoalPos;
        if (!bReloadMode)
        {
            // M24 firing bolt cycle: keep exact WPN_root stabilization so eyebox stays centered.
            const FVector DeltaPos = SrcGun.GetTranslation() - RefGun.GetTranslation();
            GoalPos = RefGun.GetTranslation() + DeltaPos * KeepPos;
        }
        else
        {
            // Mounted reload: pivot around the forward bipod hinge so the bipod feet
            // stay planted on the cover surface and ApplyPresentation() sees minimal drift.
            const FVector RefHingeWorldOffset = Fwd * (BipodHingeForwardCM * OneCM);
            const FVector HingeInGunLocal = RefGun.GetRotation().UnrotateVector(RefHingeWorldOffset);
            const FVector RefHingeCS = RefGun.GetTranslation() + RefHingeWorldOffset;
            const FVector SrcHingeCS = SrcGun.GetTranslation() + SrcGun.GetRotation().RotateVector(HingeInGunLocal);
            const FVector GoalHingeCS = RefHingeCS + (SrcHingeCS - RefHingeCS) * KeepPos;
            GoalPos = GoalHingeCS - GoalRot.RotateVector(HingeInGunLocal);
        }

        GoalPos += Fwd * ShiftFwd + Right * ShiftRight + Up * ShiftUp;
        const FQuat TremorRot = (FQuat(Right, FMath::DegreesToRadians(PitchDeg))
            * FQuat(Fwd, FMath::DegreesToRadians(RollDeg))).GetNormalized();
        GoalRot = (TremorRot * GoalRot).GetNormalized();

        FTransform StableGun;
        StableGun.Blend(SrcGun, FTransform(GoalRot, GoalPos, SrcGun.GetScale3D()), W);
        StableGun.NormalizeRotation();

        // Update ik_hand_gun BEFORE WPN_root: on PKM/LMG201/M249, WPN_root is a child
        // of ik_hand_gun (whereas M24 parents WPN_root under VM_Root). Updating the
        // parent first guarantees zero double-transform on every skeleton hierarchy.
        if (IkHandGun.IsValidToEvaluate(Bones))
        {
            const FCompactPoseBoneIndex IdxIkGun = IkHandGun.GetCompactPoseIndex(Bones);
            const FTransform NewIkGunCS = SourceSpace[IdxIkGun.GetInt()].GetRelativeTransform(SrcGun) * StableGun;
            WriteSpace[IdxIkGun.GetInt()] = NewIkGunCS;
            const FCompactPoseBoneIndex IkGunParent = Bones.GetParentBoneIndex(IdxIkGun);
            Pose[IdxIkGun] = IkGunParent.IsValid() ? NewIkGunCS.GetRelativeTransform(WriteSpace[IkGunParent.GetInt()]) : NewIkGunCS;
            Pose[IdxIkGun].NormalizeRotation();
        }

        WriteSpace[IdxGun.GetInt()] = StableGun;
        const FCompactPoseBoneIndex GunParent = Bones.GetParentBoneIndex(IdxGun);
        Pose[IdxGun] = GunParent.IsValid() ? StableGun.GetRelativeTransform(WriteSpace[GunParent.GetInt()]) : StableGun;
        Pose[IdxGun].NormalizeRotation();

        // Re-solve both arms so forend grip, pistol grip, magazine, box, cover, and bolt/charging contacts stay locked.
        SolveArm(Arms[0], Bones, Pose, SrcGun, StableGun, W, bReloadMode, OneCM);
        SolveArm(Arms[1], Bones, Pose, SrcGun, StableGun, W, bReloadMode, OneCM);
    }
};
