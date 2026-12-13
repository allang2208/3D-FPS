#include "FPSPlayerBodyGrip.h"
#include "Math/RotationMatrix.h"

namespace FPSBodyGrip
{
TArray<FTransform> ComponentBind(const FReferenceSkeleton& Ref)
{
    auto Result = Ref.GetRefBonePose();
    for (int32 I = 0; I < Result.Num(); ++I)
        if (Ref.GetParentIndex(I) >= 0) Result[I] = Result[I] * Result[Ref.GetParentIndex(I)];
    return Result;
}
FVector RelativePoint(const FTransform& Hand, const FVector& Point)
{
    return Hand.GetRotation().UnrotateVector(Point - Hand.GetLocation());
}
FQuat Align(const FVector& A, const FVector& B)
{
    return FQuat::FindBetweenNormals(A.GetSafeNormal(), B.GetSafeNormal());
}
FVector SafeOrtho(const FVector& Primary, const FVector& Preferred, const FVector& Fallback)
{
    FVector V = Preferred - Primary * FVector::DotProduct(Preferred, Primary);
    if (V.Normalize(1e-4)) return V;
    V = Fallback - Primary * FVector::DotProduct(Fallback, Primary);
    if (V.Normalize(1e-4)) return V;
    FVector A, B;
    Primary.FindBestAxisVectors(A, B);
    return A;
}
FVector ComputePalmIn(const TArray<FTransform>& Bind, int32 Hand, int32 Thumb1, int32 Idx1, int32 Mid1, int32 Pnk1)
{
    const FVector Fwd = (Bind[Mid1].GetLocation() - Bind[Hand].GetLocation()).GetSafeNormal();
    const FVector Across = (Bind[Idx1].GetLocation() - Bind[Pnk1].GetLocation()).GetSafeNormal();
    FVector In = FVector::CrossProduct(Fwd, Across).GetSafeNormal();
    if (Thumb1 != INDEX_NONE)
    {
        const FVector ToThumb = Bind[Thumb1].GetLocation() - Bind[Hand].GetLocation();
        if (FVector::DotProduct(In, ToThumb) < 0.0) In = -In;
    }
    return In;
}
}

void FFPSBodyGripRig::Initialize(const FReferenceSkeleton& Source, const FReferenceSkeleton& Target, FName From, FName To)
{
    using namespace FPSBodyGrip;
    Digits.Reset(); Descendants.Reset(); Parents.Reset(); HalfJoint.Reset(); IsFinger.Reset();
    Mount = FTransform::Identity;
    TargetPalmInLocal = FVector(0.0, 0.0, -1.0);
    SourceHand = Source.FindBoneIndex(From); TargetHand = Target.FindBoneIndex(To);
    if (SourceHand == INDEX_NONE || TargetHand == INDEX_NONE) return;
    SourceBind = ComponentBind(Source); TargetBind = ComponentBind(Target); TargetLocal = Target.GetRefBonePose();
    const FString FromSide = From.ToString().Right(1), ToSide = To.ToString().Right(1);
    for (const TCHAR* Digit : {TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")})
    {
        FDigit D; bool Valid = true;
        for (int32 J = 0; J < 3; ++J)
        {
            D.Source[J] = Source.FindBoneIndex(*FString::Printf(TEXT("%s_%02d_%s"), Digit, J + 1, *FromSide));
            D.Target[J] = Target.FindBoneIndex(*FString::Printf(TEXT("%s_%02d_%s"), Digit, J + 1, *ToSide));
            Valid &= D.Source[J] != INDEX_NONE && D.Target[J] != INDEX_NONE;
        }
        if (Valid) Digits.Add(D);
    }
    for (int32 I = 0; I < Target.GetNum(); ++I)
    {
        Parents.Add(Target.GetParentIndex(I));
        HalfJoint.Add(Target.GetBoneName(I).ToString().Contains(TEXT("_half_")));
        IsFinger.Add(Target.BoneIsChildOf(I, TargetHand));
        if (IsFinger.Last()) Descendants.Add(I);
    }
    // Match the actual anatomical palm frames, including native left-hand rigs.
    // Place the weapon against the palm, not against an assumed wrist origin.
    if (Digits.Num() == 5)
    {
        FVector P[2][3];
        for (int32 I = 0; I < 3; ++I)
        {
            const auto& D = Digits[I == 0 ? 1 : I == 1 ? 2 : 4];
            P[0][I] = RelativePoint(SourceBind[SourceHand], SourceBind[D.Source[0]].GetLocation());
            P[1][I] = RelativePoint(TargetBind[TargetHand], TargetBind[D.Target[0]].GetLocation());
        }
        const FQuat A = FRotationMatrix::MakeFromXY(P[0][1], P[0][0] - P[0][2]).ToQuat();
        const FQuat B = FRotationMatrix::MakeFromXY(P[1][1], P[1][0] - P[1][2]).ToQuat();
        const FQuat Rotation = (B * A.Inverse()).GetNormalized();
        Mount = FTransform(Rotation, (P[1][0] + P[1][1] + P[1][2]) / 3.0 - Rotation.RotateVector((P[0][0] + P[0][1] + P[0][2]) / 3.0));

        // Build full 3-axis anatomical bind alignment for every digit segment so
        // weapon rigs with rotated local finger axes (e.g. Super90/M870 BareArmsV7)
        // never twist MetaHuman fingers axially by 140-170 degrees.
        const FVector SourceAcross = (SourceBind[Digits[1].Source[0]].GetLocation() - SourceBind[Digits[4].Source[0]].GetLocation()).GetSafeNormal();
        const FVector TargetAcross = (TargetBind[Digits[1].Target[0]].GetLocation() - TargetBind[Digits[4].Target[0]].GetLocation()).GetSafeNormal();
        const FVector SourcePalmIn = ComputePalmIn(SourceBind, SourceHand, Digits[0].Source[0], Digits[1].Source[0], Digits[2].Source[0], Digits[4].Source[0]);
        const FVector TargetPalmIn = ComputePalmIn(TargetBind, TargetHand, Digits[0].Target[0], Digits[1].Target[0], Digits[2].Target[0], Digits[4].Target[0]);
        TargetPalmInLocal = TargetBind[TargetHand].GetRotation().UnrotateVector(TargetPalmIn).GetSafeNormal();

        for (int32 DI = 0; DI < Digits.Num(); ++DI)
        {
            auto& D = Digits[DI];
            const FVector RefS = (DI == 0) ? SourcePalmIn : SourceAcross;
            const FVector RefT = (DI == 0) ? TargetPalmIn : TargetAcross;
            const FVector AltS = (DI == 0) ? SourceAcross : SourcePalmIn;
            const FVector AltT = (DI == 0) ? TargetAcross : TargetPalmIn;
            for (int32 J = 0; J < 3; ++J)
            {
                const int32 AIdx = J < 2 ? J : 1, BIdx = J < 2 ? J + 1 : 2;
                const FVector XS = (SourceBind[D.Source[BIdx]].GetLocation() - SourceBind[D.Source[AIdx]].GetLocation()).GetSafeNormal();
                const FVector XT = (TargetBind[D.Target[BIdx]].GetLocation() - TargetBind[D.Target[AIdx]].GetLocation()).GetSafeNormal();
                const FVector YS = SafeOrtho(XS, RefS, AltS);
                const FVector YT = SafeOrtho(XT, RefT, AltT);
                const FVector XSLocal = SourceBind[D.Source[J]].GetRotation().UnrotateVector(XS).GetSafeNormal();
                const FVector YSLocal = SourceBind[D.Source[J]].GetRotation().UnrotateVector(YS).GetSafeNormal();
                const FVector XTLocal = TargetBind[D.Target[J]].GetRotation().UnrotateVector(XT).GetSafeNormal();
                const FVector YTLocal = TargetBind[D.Target[J]].GetRotation().UnrotateVector(YT).GetSafeNormal();
                const FQuat BasisS = FRotationMatrix::MakeFromXY(XSLocal, YSLocal).ToQuat();
                const FQuat BasisT = FRotationMatrix::MakeFromXY(XTLocal, YTLocal).ToQuat();
                D.BindAlign[J] = (BasisS * BasisT.Inverse()).GetNormalized();
                D.TargetAxisLocal[J] = XTLocal;
            }
        }
    }
    else
    {
        for (auto& D : Digits)
        {
            for (int32 J = 0; J < 3; ++J)
            {
                const int32 AIdx = J < 2 ? J : 1, BIdx = J < 2 ? J + 1 : 2;
                const FVector NativeAxis = TargetBind[D.Target[J]].GetRotation().UnrotateVector(TargetBind[D.Target[BIdx]].GetLocation() - TargetBind[D.Target[AIdx]].GetLocation()).GetSafeNormal();
                const FVector DonorAxis = SourceBind[D.Source[J]].GetRotation().UnrotateVector(SourceBind[D.Source[BIdx]].GetLocation() - SourceBind[D.Source[AIdx]].GetLocation()).GetSafeNormal();
                D.BindAlign[J] = Align(NativeAxis, DonorAxis);
                D.TargetAxisLocal[J] = NativeAxis;
            }
        }
    }
}

void FFPSBodyGripRig::Transfer(const TArray<FTransform>& SourcePose, TArray<FTransform>& TargetPose) const
{
    using namespace FPSBodyGrip;
    if (!IsValid() || SourcePose.Num() != SourceBind.Num()) return;
    if (TargetPose.Num() != TargetLocal.Num()) TargetPose = TargetLocal;
    TArray<FQuat, TInlineAllocator<342>> World, Desired;
    TArray<bool, TInlineAllocator<342>> Driven;
    TArray<int8, TInlineAllocator<342>> DigitOfBone, JointOfBone;
    World.SetNum(TargetBind.Num()); Desired.SetNum(TargetBind.Num()); Driven.Init(false, TargetBind.Num());
    DigitOfBone.Init(-1, TargetBind.Num()); JointOfBone.Init(-1, TargetBind.Num());

    const FTransform& Hand = SourcePose[SourceHand];
    const FTransform& Native = TargetBind[TargetHand];
    const FQuat Frame = (Native.GetRotation() * Mount.GetRotation() * Hand.GetRotation().Inverse()).GetNormalized();
    const FVector PalmInWorld = Native.GetRotation().RotateVector(TargetPalmInLocal).GetSafeNormal();

    for (int32 DI = 0; DI < Digits.Num(); ++DI)
    {
        const auto& D = Digits[DI];
        for (int32 J = 0; J < 3; ++J)
        {
            const int32 Tgt = D.Target[J];
            FQuat Q = (Frame * SourcePose[D.Source[J]].GetRotation() * D.BindAlign[J]).GetNormalized();
            // Match actual posed segment direction purely by rotation (scale/knuckle-spacing
            // invariant across Jason/Kaitlin and 1P arms; prevents 2-bone finger pole inversion).
            if (J < 2)
            {
                const FVector SrcSpan = Frame.RotateVector(SourcePose[D.Source[J + 1]].GetLocation() - SourcePose[D.Source[J]].GetLocation());
                if (SrcSpan.SizeSquared() > 1e-4)
                {
                    const FVector CurAxis = Q.RotateVector(D.TargetAxisLocal[J]).GetSafeNormal();
                    Q = (FQuat::FindBetweenNormals(CurAxis, SrcSpan.GetSafeNormal()) * Q).GetNormalized();
                }
            }
            Desired[Tgt] = Q;
            Driven[Tgt] = true;
            DigitOfBone[Tgt] = static_cast<int8>(DI);
            JointOfBone[Tgt] = static_cast<int8>(J);
        }
    }

    for (int32 I = 0; I < TargetBind.Num(); ++I)
    {
        const int32 Parent = Parents[I];
        const FQuat ParentPose = Parent >= 0 ? World[Parent] : FQuat::Identity;
        FQuat Local = TargetLocal[I].GetRotation();
        if (Driven[I])
        {
            Local = (ParentPose.Inverse() * Desired[I]).GetNormalized();
            const int8 DI = DigitOfBone[I], JI = JointOfBone[I];
            if (DI > 0 && DI < Digits.Num() && JI >= 0 && JI < 3)
            {
                const auto& D = Digits[DI];
                const FVector AxisLocal = D.TargetAxisLocal[JI];
                // 1) Anatomical axial-twist guard around the phalanx bone axis.
                const FQuat RefLocal = TargetLocal[I].GetRotation();
                FQuat Delta = (RefLocal.Inverse() * Local).GetNormalized();
                if (Delta.W < 0.0) Delta = FQuat(-Delta.X, -Delta.Y, -Delta.Z, -Delta.W);
                const double TwistRad = 2.0 * FMath::Atan2(FVector::DotProduct(FVector(Delta.X, Delta.Y, Delta.Z), AxisLocal), double(Delta.W));
                const double MaxTwistRad = FMath::DegreesToRadians(JI == 0 ? 22.0 : 12.0);
                if (FMath::Abs(TwistRad) > MaxTwistRad)
                {
                    const double Excess = TwistRad - FMath::Clamp(TwistRad, -MaxTwistRad, MaxTwistRad);
                    Local = (Local * FQuat(AxisLocal, -Excess)).GetNormalized();
                }
                // 2) Anatomical anti-hyperextension guard on PIP/DIP hinge joints (J=1,2):
                // fingers never bend backwards > 8 deg away from the palm.
                if (JI >= 1 && Parent >= 0)
                {
                    const FVector ParentDir = ParentPose.RotateVector(D.TargetAxisLocal[JI - 1]).GetSafeNormal();
                    const FVector CurWorldAxis = (ParentPose * Local).RotateVector(AxisLocal).GetSafeNormal();
                    const double BendRad = FMath::Acos(FMath::Clamp(FVector::DotProduct(ParentDir, CurWorldAxis), -1.0, 1.0));
                    const FVector Ortho = CurWorldAxis - ParentDir * FVector::DotProduct(CurWorldAxis, ParentDir);
                    const double MaxBackRad = FMath::DegreesToRadians(8.0);
                    if (FVector::DotProduct(Ortho, PalmInWorld) < 0.0 && BendRad > MaxBackRad)
                    {
                        const FVector HingeAxis = FVector::CrossProduct(ParentDir, CurWorldAxis).GetSafeNormal();
                        if (!HingeAxis.IsNearlyZero(1e-4))
                        {
                            const FQuat FixWorld(HingeAxis, -(BendRad - MaxBackRad));
                            const FQuat FixedWorld = (FixWorld * ParentPose * Local).GetNormalized();
                            Local = (ParentPose.Inverse() * FixedWorld).GetNormalized();
                        }
                    }
                }
            }
        }
        else if (HalfJoint[I] && Parent >= 0 && Driven[Parent])
        {
            const FQuat Delta = TargetLocal[Parent].GetRotation().Inverse() * TargetPose[Parent].GetRotation();
            Local = (FQuat::Slerp(FQuat::Identity, Delta.Inverse(), 0.5f) * Local).GetNormalized();
        }
        World[I] = (ParentPose * Local).GetNormalized();
        if (IsFinger[I])
        {
            TargetPose[I] = TargetLocal[I];
            TargetPose[I].SetRotation(Local.GetNormalized());
        }
    }
}
