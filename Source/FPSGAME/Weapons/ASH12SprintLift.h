#pragma once

#include "CoreMinimal.h"

// Oden's low carry and high carry use opposite clavicle axes. Interpolating
// their parent-local rotations can flip the entire rifle at the half-turn.
namespace ASH12SprintLift
{
    constexpr float Duration = .60f;
    constexpr float CarryEnd = .28f;
    constexpr float LoopStart = .425f;
    constexpr float SourceRate = 1.08f;

    inline bool IsRaise(FName Name)
    {
        static const FName Factory(TEXT("A_ASH12_OT_super_sprint_in"));
        static const FName Eclipse(TEXT("A_ASH12_EX_super_sprint_in"));
        static const FName Rose(TEXT("A_ASH12_RL_super_sprint_in"));
        return Name == Factory || Name == Eclipse || Name == Rose;
    }

    struct FArm
    {
        FTransform Upper;
        FTransform Lower;
        FTransform Hand;
    };

    inline FTransform Interpolate(const FTransform& A, const FTransform& B, float Weight)
    {
        return FTransform(FQuat::Slerp(A.GetRotation(), B.GetRotation(), Weight).GetNormalized(),
            FMath::Lerp(A.GetTranslation(), B.GetTranslation(), Weight),
            FMath::Lerp(A.GetScale3D(), B.GetScale3D(), Weight));
    }

    // Keep both actual link lengths. Work back from the palm through the
    // elbow to the shoulder, never through the ambiguous collar rotation.
    inline FArm BlendArm(const FArm& A, const FArm& B, float Weight,
        const FVector& LowerLocal, const FVector& HandLocal)
    {
        FArm Out{ Interpolate(A.Upper, B.Upper, Weight), Interpolate(A.Lower, B.Lower, Weight),
            Interpolate(A.Hand, B.Hand, Weight) };
        Out.Lower.SetTranslation(Out.Hand.GetTranslation() - Out.Lower.TransformVector(HandLocal));
        Out.Upper.SetTranslation(Out.Lower.GetTranslation() - Out.Upper.TransformVector(LowerLocal));
        return Out;
    }

    // Rebase a parent without stretching the descendant's local translation.
    inline FTransform ParentAt(const FTransform& Child, const FTransform& Local)
    {
        const FQuat Rotation = (Child.GetRotation() * Local.GetRotation().Inverse()).GetNormalized();
        const FVector Scale = Child.GetScale3D() * FTransform::GetSafeScaleReciprocal(Local.GetScale3D());
        return FTransform(Rotation, Child.GetTranslation() - Rotation.RotateVector(Scale * Local.GetTranslation()), Scale);
    }
}
