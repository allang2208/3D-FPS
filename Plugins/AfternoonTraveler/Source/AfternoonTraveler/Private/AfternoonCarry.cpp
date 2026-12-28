#include "AfternoonCarry.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"

namespace
{
// Matched to Garments/R15/Author/Carry.json. Anchors are the load-bearing
// points of the two leather runs below the shoulder contact and brass slider.
const FVector Pivot(24.62,6.53,88.16);
const FVector Support[]={{4.544106,14.715452,110.89822},{4.086224,-9.616775,111.54114}};
const FVector Tab[]={{20.51355,13.39290,94.74110},{27.06435,-.03824,95.78606}};
const FVector Coat[]={{20.826,7.066,81.071},{19.970,7.564,87.001},{17.878,8.284,92.939}};
const double ThighShare[]={.875,.585,.245};
const FVector Inset[]={{23.34339,5.33677,80.82607},{22.28440,5.29553,86.93482},{21.29373,5.25695,92.64946}};
const FVector Across(.43730,-.89773,.06891);
const FVector Outwards(.898794,.438371,0.);
constexpr double InvMoment=1./64.;
void ApplyAngle(FQuat& Q,FVector Step)
{
    const double A=Step.Size();
    if (A>1.e-8) Q=(FQuat(Step/A,A)*Q).GetNormalized();
}
FVector DeltaAxis(FQuat Q)
{
    if (Q.W<0.) Q=Q*-1.;
    return Q.ToRotationVector();
}
}

void FAfternoonCarry::Bind(USkeletalMeshComponent& Mesh)
{
    const auto* Asset=Mesh.GetSkeletalMeshAsset();
    if (!Asset || Mesh.GetMaterialIndex(TEXT("Suspension"))==INDEX_NONE) return;
    const auto& Ref=Asset->GetRefSkeleton();
    const FName Names[Count]={TEXT("pelvis"),TEXT("thigh_l"),TEXT("spine_01"),TEXT("spine_02"),TEXT("spine_03"),TEXT("spine_04")};
    for (int32 I=0;I<Count;++I)
    {
        Joints[I]=Ref.FindBoneIndex(Names[I]);
        if (Joints[I]==INDEX_NONE) return;
        FTransform Global=FTransform::Identity;
        for (int32 Index=Joints[I];Index!=INDEX_NONE;Index=Ref.GetParentIndex(Index))
            Global=Global*Ref.GetRefBonePose()[Index];
        InverseBind[I]=Global.Inverse();
    }
    bBound=true;
}

bool FAfternoonCarry::GetSupportFrame(FTransform& OutFrame) const
{
    if (!bBound) return false;
    // The front flap tilts up relative to the strap stops (R15 Carry.json).
    // X goes towards the rear gate, Y out of the flap, Z up the notebook.
    static const FQuat Flap=FRotationMatrix::MakeFromXY(
        Across,FVector(.882944755,.442781996,.156053399)).ToQuat();
    if (bActive)
    {
        // Strip the last pelvis pose so the current frame supplies hip motion
        // without feeding the hand constraint back into the strap solver.
        OutFrame=FTransform((LastHip.GetRotation().Inverse()*Rotation*Flap).GetNormalized(),
                            LastHip.InverseTransformPosition(Centre))*InverseBind[0];
    }
    else
    {
        OutFrame=FTransform(Flap,Pivot)*InverseBind[0];
    }
    return true;
}

void FAfternoonCarry::Advance(USkeletalMeshComponent& Mesh,float Dt)
{
    if (!bBound || LastFrame==GFrameCounter || Dt<=0.f || !Mesh.GetWorld()) return;
    const bool Reset=!bActive || GFrameCounter>LastFrame+3 || Dt>.14f;
    LastFrame=GFrameCounter;
    FTransform Skin[Count];
    for (int32 I=0;I<Count;++I) Skin[I]=InverseBind[I]*Mesh.GetBoneTransform(Joints[I]);
    const FTransform& Hip=Skin[0];
    const FVector Base=Hip.TransformPosition(Pivot);
    const bool Snap=Reset || FVector::DistSquared(Base,LastHip.TransformPosition(Pivot))>625.;
    FVector Anchor[2],Surface[3];
    Anchor[0]=Skin[4].TransformPosition(Support[0])*.59480+Skin[3].TransformPosition(Support[0])*.23727+
        Skin[5].TransformPosition(Support[0])*.16241+Skin[2].TransformPosition(Support[0])*.00552;
    Anchor[1]=Skin[4].TransformPosition(Support[1])*.60740+Skin[5].TransformPosition(Support[1])*.23668+
        Skin[3].TransformPosition(Support[1])*.15491+Skin[2].TransformPosition(Support[1])*.00101;
    for (int32 I=0;I<3;++I)
        Surface[I]=FMath::Lerp(Hip.TransformPosition(Coat[I]),Skin[1].TransformPosition(Coat[I]),ThighShare[I]);
    if (Snap)
    {
        LastHip=Hip;Centre=Base;Rotation=Hip.GetRotation();Linear=Angular=FVector::ZeroVector;
        // Buckle lengths are measured once in the live idle, not the A-pose.
        // Do not feed pose changes back into the strap lengths during a gesture.
        for (int32 I=0;I<2;++I)
        {
            LastMount[I]=Anchor[I];
            if (Length[I]<=0.) Length[I]=FVector::Distance(Anchor[I],Hip.TransformPosition(Tab[I]))-(I==0?.79:1.03);
        }
        for (int32 I=0;I<3;++I) LastSurface[I]=Surface[I];
    }
    // Project a length or contact constraint on both the centre of mass and
    // angular inertia. The support cords can pull but cannot push a bag away.
    auto Correct=[&](const FVector& Lever,const FVector& Axis,double Error)
    {
        const FVector Gradient=Lever.Cross(Axis);
        const double Impulse=-Error/(1.+InvMoment*Gradient.SizeSquared());
        Centre+=Axis*Impulse;
        ApplyAngle(Rotation,Gradient*(InvMoment*Impulse));
    };
    const int32 Steps=FMath::Clamp(FMath::CeilToInt(Dt*120.f),1,18);
    const double H=double(Dt)/Steps;
    const FVector G(0,0,Mesh.GetWorld()->GetGravityZ());
    const FVector CarrierVelocity=(Base-LastHip.TransformPosition(Pivot))/double(Dt);
    const double Damping=FMath::Exp(-8.7*H);
    Gap=100.f;
    for (int32 S=1;S<=Steps;++S)
    {
        const double Alpha=double(S)/Steps;
        FTransform Frame;Frame.Blend(LastHip,Hip,Alpha);
        const FVector Nominal=Frame.TransformPosition(Pivot);
        const FQuat FrameRotation=Frame.GetRotation();
        const FVector Normal=FrameRotation.RotateVector(Outwards);
        const FVector Old=Centre;
        const FQuat Prev=Rotation;
        Linear=CarrierVelocity+(Linear-CarrierVelocity)*Damping;
        // The backing has friction against the coat and the two sewn tabs
        // resist torsion. There is no vertical spring holding it up.
        const FVector Drift=Nominal-Centre;
        const FVector Side=FVector::VectorPlaneProject(Drift,FVector::UpVector);
        Linear+=(G+Side*337.)*H;
        Angular=Angular*FMath::Exp(-20.5*H)+DeltaAxis(FrameRotation*Rotation.Inverse())*(H*533.);
        Centre+=Linear*H;
        ApplyAngle(Rotation,Angular*H);
        bool bContact=false;
        for (int32 Pass=0;Pass<8;++Pass)
        {
            for (int32 I=0;I<2;++I)
            {
                const FVector R=Rotation.RotateVector(Tab[I]-Pivot);
                const FVector D=Centre+R-FMath::Lerp(LastMount[I],Anchor[I],Alpha);
                const double L=D.Size();
                if (L>Length[I]) Correct(R,D/L,L-Length[I]);
            }
            // Nine probes on the case back against the animated hem at three heights.
            for (int32 I=0;I<3;++I)
            {
                const FVector Cloth=FMath::Lerp(LastSurface[I],Surface[I],Alpha);
                for (int32 J=-1;J<=1;++J)
                {
                    const FVector R=Rotation.RotateVector(Inset[I]+Across*(5.95*J)-Pivot);
                    const double Clearance=(Centre+R-Cloth).Dot(Normal)+1.04*J*J;
                    if (Clearance<.33)
                    {
                        Correct(R,Normal,Clearance-.33);
                        bContact=true;
                    }
                }
            }
            // Protective stops are outside the normal swing and guard teleports and missed ticks.
            Centre=Nominal+(Centre-Nominal).GetClampedToMaxSize(3.55);
            const FVector Error=DeltaAxis(Rotation*FrameRotation.Inverse());
            if (Error.SizeSquared()>.19*.19)
            {
                Rotation=FrameRotation;
                ApplyAngle(Rotation,Error.GetClampedToMaxSize(.19));
            }
        }
        Linear=(Centre-Old)/H;
        Angular=(DeltaAxis(Rotation*Prev.Inverse())/H).GetClampedToMaxSize(4.8);
        Linear=CarrierVelocity+(Linear-CarrierVelocity).GetClampedToMaxSize(110.)*(bContact?FMath::Exp(-4.*H):1.);
        if (bContact) Angular*=FMath::Exp(-3.1*H);
    }
    LastHip=Hip;bActive=true;Draw=0.f;
    for (int32 I=0;I<2;++I)
    {
        LastMount[I]=Anchor[I];
        const FVector Ring=Centre+Rotation.RotateVector(Tab[I]-Pivot);
        Slack[I]=float(Length[I]-(Ring-Anchor[I]).Size());
        Draw=FMath::Max(Draw,-Slack[I]);
    }
    for (int32 I=0;I<3;++I)
    {
        LastSurface[I]=Surface[I];
        const FVector R=Rotation.RotateVector(Inset[I]-Pivot);
        Gap=FMath::Min(Gap,float((Centre+R-Surface[I]).Dot(Hip.GetRotation().RotateVector(Outwards))));
    }
    const FQuat DQ=Rotation*Hip.GetRotation().Inverse();
    Shift=Hip.InverseTransformVectorNoScale(Centre-Base);
    Lean=Hip.InverseTransformVectorNoScale(DeltaAxis(DQ))*57.2957795;
    Travel=float((Centre-Base).Size());
    Angle=float(FMath::RadiansToDegrees(DeltaAxis(DQ).Size()));
    const FVector X=DQ.RotateVector(FVector::ForwardVector)-FVector::ForwardVector;
    const FVector Y=DQ.RotateVector(FVector::RightVector)-FVector::RightVector;
    const FVector Z=DQ.RotateVector(FVector::UpVector)-FVector::UpVector;
    // Same packing as the project's backpack motion shader: two 3x3 transforms
    // with pivots and translations, used for the current and previous frame.
    const FVector Values[]={Base,{X.X,Y.X,Z.X},{X.Y,Y.Y,Z.Y},{X.Z,Y.Z,Z.Z},Centre-Base};
    float Data[30];
    for (int32 I=0;I<5;++I) for (int32 K=0;K<3;++K) Data[I*3+K]=float(Values[I][K]);
    FMemory::Memcpy(Data+15,Snap?Data:LastField,sizeof(LastField));
    Mesh.SetCustomPrimitiveDataFloatArray(0,MakeArrayView(Data));
    FMemory::Memcpy(LastField,Data,sizeof(LastField));
}
