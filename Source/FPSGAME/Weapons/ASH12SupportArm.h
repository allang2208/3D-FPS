#pragma once

#include "CoreMinimal.h"

class USkeletalMesh;
class USkeletalMeshComponent;

// Final component-space pass on the ASH-12 viewmodel leader, before garment followers.
struct FASH12SupportArm
{
    enum EGrip : int32 { Bare, Angled, Vertical, Tactical, Canted, Prism };
    enum EJoint : int32 { Collar, Upper, Lower, Fore2, Fore1, Wrist, FirstFinger,
        Upper1 = FirstFinger + 19, Upper2, Root, Count };
    int32 Body = INDEX_NONE;
    int32 Index[Count] = {};
    int32 FingerParent[19] = {};
    FTransform Bind[Root];
    double UpperLen = 0., LowerLen = 0.;
    FVector U0, F0, Neutral;
    FQuat BindSwing;

    struct FRelease
    {
        bool bFollowHand = false;
        double Travel = 0.;
        double DrawBack = 0.;
        double RaiseTime = -1.;
        double RaiseWeight = 1.;
    };

    void Cache(const USkeletalMesh& Asset);
    void Solve(TArray<FTransform>& Pose, const FTransform& ToView, double VerticalTangent, EGrip Grip, bool bHeavy, FRelease Release) const;
    FRelease ReleaseTravel(const USkeletalMeshComponent& Mesh) const;
    static FRelease StrikeTravel(double Seconds, double Alpha);
    static FRelease InspectTravel(double Seconds, double Alpha);
    static EGrip Equipped(const USkeletalMeshComponent& Mesh);
};
