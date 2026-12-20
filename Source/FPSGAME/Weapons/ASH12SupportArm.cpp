#include "ASH12SupportArm.h"
#include "../FPSGAMECharacter.h"
#include "FPSGunplayAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

namespace ASH12Support
{
struct FSeat
{
    FVector To;
    FQuat Target;
    FQuat Fingers[19];
};
struct FContact
{
    FVector From, Withdraw;
    FSeat Held, Open;
};
#include "ASH12SupportContacts.inl"

static const FName Joints[] = {
    TEXT("clavicle_l"), TEXT("upperarm_l"), TEXT("lowerarm_l"),
    TEXT("lowerarm_twist_02_l"), TEXT("lowerarm_twist_01_l"), TEXT("hand_l"),
    TEXT("index_metacarpal_l"), TEXT("index_01_l"), TEXT("index_02_l"), TEXT("index_03_l"),
    TEXT("middle_metacarpal_l"), TEXT("middle_01_l"), TEXT("middle_02_l"), TEXT("middle_03_l"),
    TEXT("thumb_01_l"), TEXT("thumb_02_l"), TEXT("thumb_03_l"),
    TEXT("pinky_metacarpal_l"), TEXT("pinky_01_l"), TEXT("pinky_02_l"), TEXT("pinky_03_l"),
    TEXT("ring_metacarpal_l"), TEXT("ring_01_l"), TEXT("ring_02_l"), TEXT("ring_03_l"),
    TEXT("upperarm_twist_01_l"), TEXT("upperarm_twist_02_l"), TEXT("WPN_root")
};

// Closest unit direction inside a cone. Projecting directions leaves bone lengths unchanged.
FVector Inside(const FVector& D,const FVector& Axis,double Minimum)
{
    const double Cos = D | Axis;
    if (Cos >= Minimum) return D;
    const double C = FMath::Clamp(Minimum,-.99999,.99999);
    const FVector Tangent = (D - Axis * Cos).GetSafeNormal(UE_SMALL_NUMBER,FVector(0.,-1.,0.));
    return Axis*C + Tangent*FMath::Sqrt(1.-C*C);
}
}

void FASH12SupportArm::Cache(const USkeletalMesh& Asset)
{
    static_assert(UE_ARRAY_COUNT(ASH12Support::Joints)==Count);
    Body=INDEX_NONE;
    static const FName Ids[]={TEXT("SK_ASH12_Surface"),TEXT("SK_ASH12_EclipseX_Manny"),TEXT("SK_ASH12_RoseLine_Manny")};
    int32 Variant=INDEX_NONE;
    for (int32 I=0; I<3; ++I)
        if (Asset.GetFName()==Ids[I]) Variant=I;
    if (Variant==INDEX_NONE) return;
    const FReferenceSkeleton& Ref=Asset.GetRefSkeleton();
    for (int32 I=0; I<Count; ++I)
    {
        Index[I]=Ref.FindBoneIndex(ASH12Support::Joints[I]);
        if (Index[I]==INDEX_NONE) return;
        if (I==Root) continue;
        if (I>=FirstFinger && I<Upper1)
        {
            const int32 P=Ref.GetParentIndex(Index[I]);
            if (P!=Index[Wrist] && P!=Index[I-1]) return;
            FingerParent[I-FirstFinger]=P;
            continue;
        }
        Bind[I]=FTransform::Identity;
        for (int32 J=Index[I]; J!=INDEX_NONE; J=Ref.GetParentIndex(J))
            Bind[I]*=Ref.GetRefBonePose()[J];
    }
    U0=Bind[Lower].GetLocation()-Bind[Upper].GetLocation();
    F0=Bind[Wrist].GetLocation()-Bind[Lower].GetLocation();
    UpperLen=U0.Size(); LowerLen=F0.Size();
    if (UpperLen<1. || LowerLen<1. || (U0^F0).IsNearlyZero()) return;
    Neutral=Bind[Wrist].GetRotation().UnrotateVector(F0/LowerLen);
    BindSwing=FQuat::FindBetweenNormals(U0/UpperLen,F0/LowerLen);
    Body=Variant;
}

FASH12SupportArm::EGrip FASH12SupportArm::Equipped(const USkeletalMeshComponent& Mesh)
{
    const auto* Owner=Cast<AFPSGAMECharacter>(Mesh.GetOwner());
    if (!Owner) return Bare;
    if (Owner->HasAngledForegrip()) return Angled;
    if (Owner->HasCantedForegrip()) return Canted;
    if (Owner->HasVerticalForegrip())
    {
        static const FString Slot(TEXT("underbarrel"));
        const FString* Part=Owner->AppliedWeaponVisualParts.Find(Slot);
        return Part && *Part==TEXT("tactical_vertical_foregrip") ? Tactical : Vertical;
    }
    if (Owner->HasPrismHandstop()) return Prism;
    return Bare;
}

FASH12SupportArm::FRelease FASH12SupportArm::StrikeTravel(double Seconds, double Alpha)
{
    // Open before the butt crosses the view, then catch the fore-end on recovery.
    const double T=Seconds*120.;
    return {false,24.*Alpha*FMath::SmoothStep(0.,17.,T)*(1.-FMath::SmoothStep(82.,106.,T)),0.};
}

FASH12SupportArm::FRelease FASH12SupportArm::InspectTravel(double Seconds, double Alpha)
{
    // Lead the sharp downward movement of the inspection by opening the
    // fingers before the barrel rises. Return control on the descending arc.
    const double T=Seconds*120.;
    const double Lead=Alpha*FMath::SmoothStep(1.,23.,T)*(1.-FMath::SmoothStep(25.,34.,T));
    return {true,22.*Lead,6.*Lead};
}

FASH12SupportArm::FRelease FASH12SupportArm::ReleaseTravel(const USkeletalMeshComponent& Mesh) const
{
    // Resolve the authored intent, not an inter-key error in local-space IK.
    // The final blend can carry the sprint loop on either input.
    const auto* Anim=Cast<UFPSGunplayAnimInstance>(Mesh.GetAnimInstance());
    if (!Anim || Body==INDEX_NONE) return {};
    struct FCues
    {
        FName Free[4];
        FName Strikes[6];
        explicit FCues(const TCHAR* Prefix)
        {
            int32 I=0;
            for (const TCHAR* Clip : {TEXT("inspect"), TEXT("super_sprint_in"),
                TEXT("super_sprint_loop"),TEXT("super_sprint_out")})
                Free[I++]=FName(*FString::Printf(TEXT("A_ASH12_%s_%s"),Prefix,Clip));
            I=0;
            for (const TCHAR* Clip : {TEXT("melee_miss_01"),TEXT("melee_hit_01"),
                TEXT("melee_miss_02"),TEXT("melee_hit_02"),TEXT("melee_miss_03"),TEXT("melee_hit_03")})
                Strikes[I++]=FName(*FString::Printf(TEXT("A_ASH12_%s_%s"),Prefix,Clip));
        }
        bool Match(const UAnimSequence* AnimClip) const
        {
            if (AnimClip) for (const FName N:Free) if (AnimClip->GetFName()==N) return true;
            return false;
        }
    };
    static const FCues ByBody[]={FCues(TEXT("OT")),FCues(TEXT("EX")),FCues(TEXT("RL"))};
    const FCues& Cue=ByBody[Body];
    if (Anim->ActionAlpha>UE_SMALL_NUMBER && Anim->ActionClip)
    {
        const FName Action=Anim->ActionClip->GetFName();
        for (const FName Name:Cue.Strikes)
            if (Name==Action) return StrikeTravel(Anim->ActionTime,Anim->ActionAlpha);
        if (Action==Cue.Free[0]) return InspectTravel(Anim->ActionTime,Anim->ActionAlpha);
        if (Cue.Match(Anim->ActionClip)) return {true};
    }
    if (Anim->SprintAlpha>UE_SMALL_NUMBER)
    {
        // The same raise track switches from the secondary to the primary
        // evaluator. Drive the opening from its continuous source time; the
        // moving loop's distance alone delays it until the wrist is lifting.
        const bool bRaiseA=Anim->SprintClip && Anim->SprintClip->GetFName()==Cue.Free[1];
        const bool bRaiseB=Anim->SprintLoopClip && Anim->SprintLoopClip->GetFName()==Cue.Free[1];
        if (bRaiseA || bRaiseB)
        {
            const double At=bRaiseA ? Anim->SprintTime : Anim->SprintLoopTime;
            return {true,30.*Anim->SprintAlpha*FMath::SmoothStep(0.,.38,At),0.,At,Anim->SprintAlpha};
        }
        if (Cue.Match(Anim->SprintClip) ||
            (Anim->SprintLoopAlpha>UE_SMALL_NUMBER && Cue.Match(Anim->SprintLoopClip))) return {true};
    }
    return {};
}

void FASH12SupportArm::Solve(TArray<FTransform>& Pose,const FTransform& ToView,
    double VerticalTangent,EGrip Grip,bool bHeavy,FRelease Release) const
{
    using namespace ASH12Support;
    if (Body==INDEX_NONE || !Pose.IsValidIndex(Index[Root]) || !Pose.IsValidIndex(Index[Upper2])) return;
    FTransform& Hand=Pose[Index[Wrist]];
    const FTransform& Gun=Pose[Index[Root]];
    if (Hand.GetScale3D().GetAbsMin()<UE_SMALL_NUMBER || Gun.GetScale3D().GetAbsMin()<UE_SMALL_NUMBER) return;

    // Separate a genuine release from local-space interpolation error.
    const FContact& Fit=Contacts[Body][Grip];
    const FVector Local=Gun.GetRotation().UnrotateVector(Hand.GetLocation()-Gun.GetLocation());
    const FQuat RelRot=Gun.GetRotation().Inverse()*Hand.GetRotation();
    const FVector Departure=Local-Contacts[Body][Bare].From;
    const bool bRaising=Release.RaiseTime>=0.;
    const double Distance=Release.bFollowHand && !bRaising ? FMath::Max(Departure.Size(),Release.Travel) : Release.Travel;
    const bool bStrike=!Release.bFollowHand && Release.Travel>0.;
    // The fingers uncurl first. Then the open hand passes the outer edge of
    // that particular foregrip. Run the same curve backwards on return.
    const double Unwrap=FMath::SmoothStep(.48,6.2,Distance);
    const double Slide=FMath::SmoothStep(5.,16.,Distance);
    const double High=FMath::SmoothStep(5.,10.,Departure.Z);
    const double Free=bRaising ? FMath::SmoothStep(10.,30.,Distance) :
        bStrike ? FMath::SmoothStep(10.,24.,Distance) :
        FMath::Max(FMath::SmoothStep(13.,29.,Distance),High*FMath::SmoothStep(10.,16.,Distance));
    if (Distance<30. || (bRaising && Release.RaiseTime<.51))
    {
        FTransform Saved[19];
        for(int32 J=0; J<19; ++J)
            Saved[J]=Pose[Index[FirstFinger+J]].GetRelativeTransform(Pose[FingerParent[J]]);
        FVector Open=FMath::Lerp(Fit.Held.To,Fit.Open.To,Unwrap)+Fit.Withdraw*Slide;
        // Draw the palm back only once the fingers have cleared the sides.
        const double Cleared=Grip==Vertical ? .78 : .42;
        Open.Y-=FMath::SmoothStep(Cleared,1.,Slide)*(3.+Release.DrawBack);
        // The canted grip protrudes farther left. Clear its swept volume
        // before handing position and rotation back to the free animation.
        FVector Away=Local;
        const double Outside=bStrike ? 22. : (Grip==Canted ? 21. : 18.);
        Away.X+=FMath::Max(0.,Outside-Local.X)*(1.-FMath::SmoothStep(24.,30.,Distance));
        FVector Target=FMath::Lerp(Open,Away,Free);
        if (bRaising)
        {
            // Peel along the fitted hardware first. Once clear, let the
            // support wrist fall below the lifting barrel in camera space,
            // then meet the existing M4/HK416 running swing on its own clock.
            const double Sweep=FMath::SmoothStep(.132,.445,Release.RaiseTime);
            const FVector LowArc=FMath::Lerp(FVector(42.,-15.,-26.),FVector(30.,-21.,-28.),Sweep);
            const double Join=FMath::SmoothStep(.255,.51,Release.RaiseTime)
                * FMath::SmoothStep(.56,1.,Release.RaiseWeight);
            const FVector GuideLocal=Gun.GetRotation().UnrotateVector(
                ToView.InverseTransformPosition(LowArc*ToView.GetScale3D().GetAbsMax())-Gun.GetLocation());
            const FVector FreePath=FMath::Lerp(GuideLocal,Local,Join);
            // Attached grips extend below the rail. Finish opening the
            // thumb around the hardware before crossing to the low arc.
            const double ClearStart=Grip==Bare ? 7. : 11.;
            const double ClearEnd=Grip==Bare ? 22. : 24.;
            Target=FMath::Lerp(Open,FreePath,FMath::SmoothStep(ClearStart,ClearEnd,Distance));
        }
        const FQuat Palm=FQuat::Slerp(Fit.Held.Target,Fit.Open.Target,Unwrap);
        const FQuat Rotation=FQuat::Slerp(Palm,RelRot,Free);
        Hand.SetLocation(Gun.GetLocation()+Gun.GetRotation().RotateVector(Target));
        Hand.SetRotation((Gun.GetRotation()*Rotation).GetNormalized());
        for(int32 J=0; J<19; ++J)
        {
            const FQuat Finger=FQuat::Slerp(Fit.Held.Fingers[J],Fit.Open.Fingers[J],Unwrap);
            Saved[J].SetRotation(FQuat::Slerp(Finger,Saved[J].GetRotation(),Free).GetNormalized());
            Pose[Index[FirstFinger+J]]=Saved[J]*Pose[FingerParent[J]];
        }
    }

    const FQuat ViewQ=ToView.GetRotation();
    const FVector H=ToView.TransformPosition(Hand.GetLocation());
    const FVector Forward=(ViewQ*Hand.GetRotation()).RotateVector(Neutral);
    const double Scale=ToView.GetScale3D().GetAbsMax();
    if (Scale<UE_SMALL_NUMBER) return;
    const double A=UpperLen*Scale, B=LowerLen*Scale;
    FVector ReachGuide=H-FVector(16.,-19.,-37.)*Scale;
    ReachGuide.X=FMath::Max(12.*Scale,ReachGuide.X);
    const FVector Guide=ReachGuide.GetSafeNormal();
    // Tangent correction stays bounded even as the wrist passes the eye.
    FVector F=(Forward+.46*(Guide-Forward*(Forward|Guide))).GetSafeNormal();

    // Constrain the entire shoulder rim, including the sleeve, below the near
    // view frustum. Start with the wrist and work backwards, so an unreachable
    // shoulder never pulls the hand or muzzle off their respective anchors.
    const FVector N=FVector(FMath::Clamp(VerticalTangent,.89,1.28),0.,1.).GetSafeNormal();
    // The mail rim has an extra centimetre of clearance. At very wide
    // angles preserve elbow flexion instead of forcing full extension.
    const double Guard=(bHeavy?14.:13.)*Scale;
    F=Inside(F,N,((H|N)-A+Guard+1.5*Scale)/B);
    const FVector E=H-B*F;
    const FVector Anchor=FVector(-6.,-19.,-24.)*Scale;
    FVector Reach=E-Anchor;
    Reach.X=FMath::Max(Reach.X,20.*Scale);
    FVector U=Reach.GetSafeNormal();
    const FVector Outward(0.,-1.,-.45);
    const FVector Pole=(Outward-F*(Outward|F)).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
    for(int32 I=0;I<2;++I)
    {
        const double D=U|F;
        const FVector V=U-F*D;
        const FVector Side=V.GetSafeNormal(UE_SMALL_NUMBER,Pole);
        const double C=FMath::Clamp(D,-.63,.89);
        U=Side*FMath::Sqrt(1.-C*C)+F*C;
        U=Inside(U,N,((E|N)+Guard)/A);
    }
    const FVector S=E-U*A;
    const FVector Shoulder=ToView.InverseTransformPosition(S);
    const FVector Elbow=ToView.InverseTransformPosition(E);
    const FVector UpperDir=ViewQ.UnrotateVector(U), ForeDir=ViewQ.UnrotateVector(F);
    const FVector Plane=(UpperDir^ForeDir).GetSafeNormal(UE_SMALL_NUMBER,ViewQ.UnrotateVector(F^Pole));
    const FQuat Motion=Hand.GetRotation()*Bind[Wrist].GetRotation().Inverse();
    const FQuat Aligned=(FQuat::FindBetweenNormals(Motion.RotateVector(F0/LowerLen),ForeDir)*Motion).GetNormalized();
    // Use a continuous signed cross product instead of unwrapping the
    // pronation angle independently on either side of +/-180 degrees.
    const FVector ReferencePlane=Aligned.RotateVector((U0^F0).GetSafeNormal());
    const double Spread=.54*(ForeDir|(Plane^ReferencePlane));
    const FQuat LowerQ=FQuat(ForeDir,-Spread)*Aligned;
    const FQuat UpperQ=(FQuat::FindBetweenNormals(ForeDir,UpperDir)*LowerQ*BindSwing).GetNormalized();

    auto Put=[&](int32 Joint,const FVector& Where,const FQuat& Delta)
    {
        FTransform& Bone=Pose[Index[Joint]];
        Bone.SetRotation((Delta*Bind[Joint].GetRotation()).GetNormalized());
        Bone.SetLocation(Where);
    };
    // Move the collar, upper arm and both upper helpers together. The shoulder
    // vertices are shared by all of them; translating only upperarm tears the seam.
    for(int32 I : {Collar,Upper,Upper1,Upper2})
        Put(I,Shoulder+UpperQ.RotateVector(Bind[I].GetLocation()-Bind[Upper].GetLocation()),UpperQ);
    for(int32 I : {Lower,Fore2,Fore1})
    {
        const double Share=I==Lower?0.:(I==Fore2?.5:1.);
        const FQuat Q=FQuat(ForeDir,Spread*Share)*LowerQ;
        Put(I,Elbow+Q.RotateVector(Bind[I].GetLocation()-Bind[Lower].GetLocation()),Q);
    }
}
