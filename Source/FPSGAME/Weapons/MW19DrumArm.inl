// The shared R5 drum take splices two different shoulder/elbow solutions
// at f126/127. Work in receiver space, upstream of grip and sleeve fitting.
// No history, loading or time integration: a resumed action uses the same arc.
#include "Animation/AnimSequence.h"

namespace MW19DrumArm
{
struct FArmKey
{
    FVector3f Wrist;
    FQuat4f Upper, Lower, Hand;
};
struct FTake
{
    FName Clip;
    const FArmKey* Keys;
    int32 Count;
};
#include "MW19DrumArmKeys.inl"

static const FTake* Find(const UAnimSequence* Clip)
{
    if (!Clip) return nullptr;
    const FName Name=Clip->GetFName();
    for (const FTake& Take:Clips)
        if (Take.Clip==Name) return &Take;
    return nullptr;
}

// Uniform Hermite interpolation. Bake supplies quaternions in a common
// hemisphere so a sign change cannot send the wrist through a full turn.
static FArmKey Sample(const FArmKey* Keys,int32 Count,double Time)
{
    const int32 I=FMath::Clamp(FMath::FloorToInt(Time),0,Count-2);
    const float T=float(FMath::Clamp(Time-I,0.,1.));
    const auto& A=Keys[FMath::Max(0,I-1)];
    const auto& B=Keys[I];
    const auto& C=Keys[I+1];
    const auto& D=Keys[FMath::Min(Count-1,I+2)];
    const auto Curve=[&](auto Member)
    {
        return B.*Member*(1.f-T*T*(3.f-2.f*T)) + C.*Member*(T*T*(3.f-2.f*T))
             + (C.*Member-A.*Member)*(.5f*T*(1.f-T)*(1.f-T))
             - (D.*Member-B.*Member)*(.5f*T*T*(1.f-T));
    };
    return {Curve(&FArmKey::Wrist),Curve(&FArmKey::Upper).GetNormalized(),
        Curve(&FArmKey::Lower).GetNormalized(),Curve(&FArmKey::Hand).GetNormalized()};
}

static void Join(const FReferenceSkeleton& Ref,TArray<FTransform>& Pose,const UFPSGunplayAnimInstance& Anim,
    int32 Upper,int32 Lower,int32 Hand,const TArray<int32>& UpperChain,const TArray<int32>& LowerChain)
{
    const double Frame=double(Anim.ActionTime)*60.;
    const bool Lift=Frame>108. && Frame<137.1;
    const bool Return=Frame>146.7 && Frame<170.;
    if ((!Lift && !Return) || Anim.ActionAlpha<=UE_SMALL_NUMBER) return;
    const auto* Take=Find(Anim.ActionClip.Get());
    if (!Take || (Return && Take->Count<=16)) return;
    static const FName Gun(TEXT("WPN_root"));
    const int32 RootIndex=Ref.FindBoneIndex(Gun);
    if (!Pose.IsValidIndex(RootIndex)||!Pose.IsValidIndex(Upper)||!Pose.IsValidIndex(Lower)||!Pose.IsValidIndex(Hand))return;
    const auto& Root=Pose[RootIndex];
    const double Mix=double(Anim.ActionAlpha)*(Lift
        ? FMath::SmoothStep(108.,114.,Frame)*(1.-FMath::SmoothStep(136.,137.1,Frame))
        : FMath::SmoothStep(146.7,149.,Frame)*(1.-FMath::SmoothStep(164.,170.,Frame)));
    if (Mix<=UE_SMALL_NUMBER) return;
    const auto K=Lift ? Sample(Take->Keys,16,(Frame-108.)*.5)
                      : Sample(Take->Keys+16,Take->Count-16,(Frame-146.)*.5);
    const auto Turn=[&](int32 Bone,const FQuat4f& Local)
    {
        const FQuat Old=Pose[Bone].GetRotation();
        const FQuat Goal=Root.GetRotation()*FQuat(Local);
        return (FQuat::Slerp(Old,Goal,Mix)*Old.Inverse()).GetNormalized();
    };
    const FQuat U=Turn(Upper,K.Upper), L=Turn(Lower,K.Lower), H=Turn(Hand,K.Hand);
    const FVector S0=Pose[Upper].GetLocation(), E0=Pose[Lower].GetLocation(), W0=Pose[Hand].GetLocation();
    // Solve backwards from the working wrist. Rotate the live links, never
    // interpolate joint positions independently or change skin/bone scale.
    const FVector W=FMath::Lerp(W0,Root.TransformPositionNoScale(FVector(K.Wrist)),Mix);
    const FVector E=W+L.RotateVector(E0-W0);
    const FVector S=E+U.RotateVector(S0-E0);
    auto Move=[&](int32 I,const FVector& From,const FVector& To,const FQuat& Delta)
    {
        auto& P=Pose[I];
        P.SetLocation(To+Delta.RotateVector(P.GetLocation()-From));
        P.SetRotation((Delta*P.GetRotation()).GetNormalized());
    };
    for (int32 I:UpperChain) Move(I,S0,S,U);
    for (int32 I:LowerChain) Move(I,E0,E,L);
    // Keep every finger in its current local pose, including the matched
    // slap channel and the receiver-specific grip curls.
    for(int32 I=Hand;I<Ref.GetNum();++I)
        if (I==Hand || Ref.BoneIsChildOf(I,Hand)) Move(I,W0,W,H);
}
}
