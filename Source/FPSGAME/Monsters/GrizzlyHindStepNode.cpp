#include "GrizzlyHindStepNode.h"
#include "GrizzlyBearMonster.h"
#include "MonsterGroundSupport.h"
#include "QuadrupedAnimationTemplate.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace GrizzlySteps
{
    // Remaining time for predicting the next support. Never spend distance
    // which the body did not actually cover. The sweep also has authored travel.
    static float TimeToPlant(float Key,bool Triple)
    {
        const float End=Triple?(Key<46.f?34.f:Key<95.f?80.f:149.f):65.f;
        return FMath::Max(0.f,End-Key)/(60.f*GrizzlyTuning::ClawRate);
    }

    static FVector Direction(const FVector& V,const FVector& Fallback)
    {
        return V.GetSafeNormal(UE_DOUBLE_SMALL_NUMBER,Fallback);
    }
}

FGrizzlyHindStepNode::FGrizzlyHindStepNode()
{
    Alpha=1.f;
    Pelvis.BoneName=TEXT("hips");
    Spine.BoneName=TEXT("spine2");
    const TCHAR* Names[2][5]={
        {TEXT("rearUpr_L"),TEXT("rearLwr_L"),TEXT("rearHorselink_L"),TEXT("rearFoot_L"),TEXT("rearToe_L")},
        {TEXT("rearUpr_R"),TEXT("rearLwr_R"),TEXT("rearLeg_R_03"),TEXT("rearFoot_R"),TEXT("rearToe_R")}};
    for(int32 I=0;I<2;++I)
        for(int32 J=0;J<5;++J)Legs[I].Chain[J].BoneName=Names[I][J];
}

void FGrizzlyHindStepNode::InitializeBoneReferences(const FBoneContainer& Bones)
{
    Pelvis.Initialize(Bones);
    Spine.Initialize(Bones);
    for(auto& Leg:Legs)for(auto& Bone:Leg.Chain)Bone.Initialize(Bones);
}

bool FGrizzlyHindStepNode::IsValidToEvaluate(const USkeleton*,const FBoneContainer& Bones)
{
    if(!bReady || Weight<=0.f || !Pelvis.IsValidToEvaluate(Bones) || !Spine.IsValidToEvaluate(Bones))return false;
    for(const auto& Leg:Legs)
        for(int32 J=0;J<4;++J)if(!Leg.Chain[J].IsValidToEvaluate(Bones))return false;
    return true;
}

void FGrizzlyHindStepNode::CacheReference(USkeletalMesh* Asset)
{
    if(CachedMesh.Get()==Asset)return;
    CachedMesh=Asset;
    bReady=false;
    LastAction=NAME_None;
    if(!Asset)return;
    const auto& Ref=Asset->GetRefSkeleton();
    TArray<FTransform> Bind=Ref.GetRefBonePose();
    for(int32 I=0;I<Bind.Num();++I)
        if(Ref.GetParentIndex(I)!=INDEX_NONE)Bind[I]*=Bind[Ref.GetParentIndex(I)];
    const int32 Head=Ref.FindBoneIndex(TEXT("head")),Hip=Ref.FindBoneIndex(Pelvis.BoneName);
    if(Head==INDEX_NONE || Hip==INDEX_NONE)return;
    ForwardCS=(Bind[Head].GetLocation()-Bind[Hip].GetLocation()).GetSafeNormal2D();
    if(ForwardCS.IsNearlyZero())return;
    RightCS=FVector::CrossProduct(FVector::UpVector,ForwardCS);
    for(int32 I=0;I<2;++I)
    {
        auto& Leg=Legs[I];
        int32 Joints[5];
        for(int32 J=0;J<5;++J)
        {
            Joints[J]=Ref.FindBoneIndex(Leg.Chain[J].BoneName);
            if(Joints[J]==INDEX_NONE || (J>0 && Ref.GetParentIndex(Joints[J])!=Joints[J-1]))return;
        }
        const auto& Paw=Bind[Joints[3]];
        Leg.Side=FVector::DotProduct(Paw.GetLocation(),RightCS)>0.?1.f:-1.f;
        // R6 contact positions in unscaled mesh cm. The right hind paw
        // starts 19.2 cm ahead of the left, also in the final recovery pose.
        Leg.Stance=ForwardCS*(I==0?-70.:-50.8)+RightCS*(27.2*Leg.Side);
        Leg.Hock=Bind[Joints[2]].GetLocation()-Paw.GetLocation();
        Leg.PawBind=Paw.GetRotation();
        Leg.ToeBind=Bind[Joints[4]].GetRotation();
    }
    bReady=true;
}

void FGrizzlyHindStepNode::Prepare(const AGrizzlyBearMonster* Bear,
    const UQuadrupedTemplateAnimInstance* Anim,float Dt)
{
    Weight=0.f;
    const bool Triple=Anim && Anim->ActiveAction==TEXT("AttackTripleClaw");
    if(!Bear || !Anim || (!Triple && Anim->ActiveAction!=TEXT("AttackSingleSweep")) ||
        Bear->IsMonsterDead() || !Bear->GetCharacterMovement()->IsMovingOnGround() ||
        Bear->GetMesh()->IsSimulatingPhysics())
    {
        LastAction=NAME_None;
        return;
    }
    auto* Mesh=Bear->GetMesh();
    CacheReference(Mesh->GetSkeletalMeshAsset());
    if(!bReady)return;
    const float Key=Anim->ActionTime*60.f;
    const FTransform Current=Mesh->GetComponentTransform();
    const bool Reset=LastAction!=Anim->ActiveAction || Key<LastKey-.5f || Dt>.2f ||
        FVector::DistSquared(Current.GetLocation(),Frame.GetLocation())>FMath::Square(160.) ||
        Current.GetRotation().AngularDistance(Frame.GetRotation())>UE_DOUBLE_PI*.33;
    LastAction=Anim->ActiveAction;
    LastKey=Key;
    Frame=Current;
    Dt=FMath::Clamp(Dt,0.f,.12f);
    const float Scale=FMath::Max(.01f,float(Frame.GetScale3D().Z));
    const FVector Forward=Frame.TransformVectorNoScale(ForwardCS).GetSafeNormal2D();
    const FVector Right=FVector::CrossProduct(FVector::UpVector,Forward);
    FMonsterGroundProbe Probe(Bear);
    auto Place=[&](FVector P)
    {
        FPlant Result;
        Result.Heading=Frame.GetRotation();
        P.Z=Frame.GetLocation().Z;
        Result.Pad=P;
        FHitResult Hit;
        if(Probe.Trace(Bear->GetWorld(),P+FVector(0,0,64),P-FVector(0,0,86),FVector::UpVector,
            Bear->GetCharacterMovement()->GetWalkableFloorZ(),Hit))
        {
            Result.Pad=Hit.ImpactPoint;
            Result.Normal=Hit.ImpactNormal.GetSafeNormal();
        }
        return Result;
    };
    if(Reset)
    {
        bEngaged=false;
        Swing=INDEX_NONE;
        NextFoot=0;
        Phase=Load=0.f;
        PelvisDelta=FVector::ZeroVector;
        for(auto& Leg:Legs)
        {
            Leg.LastHome=Frame.TransformPosition(Leg.Stance);
            Leg.Velocity=FVector::ZeroVector;
            Leg.Plant=Leg.Landing=Place(Leg.LastHome);
        }
    }

    // Melee movement is swept manually, so GetVelocity() may be zero. Use
    // the smoothed mesh frame including yaw on simulated proxies as well.
    float Need[2]={};
    for(int32 I=0;I<2;++I)
    {
        auto& Leg=Legs[I];
        const FVector Home=Frame.TransformPosition(Leg.Stance);
        const FVector D=(Home-Leg.LastHome)*FVector(1,1,0);
        Leg.LastHome=Home;
        if(Dt>SMALL_NUMBER)
            Leg.Velocity=FMath::Lerp(Leg.Velocity,(D/Dt).GetClampedToMaxSize(680.),1.-FMath::Exp(-31.*Dt));
        const FVector Lag=(Home-Leg.Plant.Pad)*FVector(1,1,0);
        const float Error=float(Lag.Size());
        // A paw already planted ahead can wait for the hips to pass it.
        Need[I]=FVector::DotProduct(Lag,Leg.Velocity)<0. && Leg.Velocity.SizeSquared()>FMath::Square(55.) ?
            FMath::Max(0.f,Error-45.f):Error;
    }
    if(Swing==INDEX_NONE && Dt>SMALL_NUMBER && Key<(Triple?171.f:99.f))
    {
        const int32 Other=1-NextFoot;
        const int32 I=Need[Other]>Need[NextFoot]+18.f?Other:NextFoot;
        auto& Leg=Legs[I];
        const float Speed=float(Leg.Velocity.Size2D());
        if(Need[I]>(Speed>65.f?7.f:13.f))
        {
            Swing=I;
            NextFoot=1-I;
            Phase=0.f;
            bEngaged=true;
            Duration=FMath::Clamp(68.f/FMath::Max(1.f,Speed),.145f,.225f);
            Stride=FMath::Clamp(FMath::Max(Need[I],Speed*Duration)/68.f,.22f,1.f);
            Leg.Landing=Leg.Plant;
        }
    }

    // In the sweep, replace the source's fixed one-metre catch-up steps
    // even when collision shortened that displacement to almost zero.
    if(!bEngaged && Triple)return;
    Weight=FMath::SmoothStep(0.f,6.f,Key)*(1.f-FMath::SmoothStep(Triple?173.f:104.f,Triple?197.f:137.f,Key));
    Alpha=Weight;
    if(Weight<=0.f)return;
    Load*=FMath::Exp(-17.f*Dt);
    float Transfer=0.f;
    for(int32 I=0;I<2;++I)
    {
        auto& Leg=Legs[I];
        FPlant Paw=Leg.Plant;
        float Pitch=0.f,Lift=0.f;
        if(Swing==I)
        {
            const float Old=Phase;
            const float Speed=float(Leg.Velocity.Size2D());
            const float Interval=FMath::Clamp(68.f/FMath::Max(1.f,Speed),.145f,.225f);
            Duration=FMath::Lerp(Duration,Interval,1.f-FMath::Exp(-22.f*Dt));
            Phase=FMath::Min(1.f,Phase+Dt/Duration);
            if(Old<.78f)
            {
                const float Left=GrizzlySteps::TimeToPlant(Key,Triple);
                const float Horizon=FMath::Min(Left,Duration*(1.f-Phase+.45f));
                // Centre the stride under the hips in motion. Restore the
                // staggered stance as the bear braces for the final blow.
                const float Drive=FMath::SmoothStep(35.f,275.f,Speed)*FMath::SmoothStep(0.f,.17f,Left);
                FVector Aim=Leg.LastHome+Leg.Velocity*Horizon+Forward*((I==0?8.:-8.)*Scale*Drive);
                if(Old>0.f)
                    Aim=FMath::Lerp(Leg.Landing.Pad,Aim,1.-FMath::Exp(-32.*Dt));
                // Re-sample the height only when the intended footfall moves.
                if(Old<=0.f || FVector::DistSquared2D(Aim,Leg.Landing.Pad)>16. || Phase>=.78f)
                    Leg.Landing=Place(Aim);
            }
            const float U=Phase,Arc=16.f*FMath::Square(U*(1.f-U));
            const float Progress=FMath::SmoothStep(.045f,.97f,U);
            Paw.Pad=FMath::Lerp(Leg.Plant.Pad,Leg.Landing.Pad,Progress);
            Paw.Pad+=Right*(Leg.Side*Arc*Stride*2.1f*Scale);
            Paw.Normal=FMath::Lerp(Leg.Plant.Normal,Leg.Landing.Normal,Progress).GetSafeNormal();
            Paw.Heading=FQuat::Slerp(Leg.Plant.Heading,Leg.Landing.Heading,Progress).GetNormalized();
            // Roll off the toes, flex the hock and show the pads just before
            // planting. The free paw describes a low arc outside the stance.
            const float Roll=FMath::Sin(UE_PI*2.f*U);
            Pitch=FMath::DegreesToRadians((Roll>0.f?17.f:8.f)*Roll*Stride);
            Lift=Arc*(2.2f+7.8f*Stride)*Scale;
            Transfer=-Leg.Side*Arc*Stride;
            if(Phase>=1.f)
            {
                Leg.Plant=Leg.Landing;
                Load=Stride;
                Swing=INDEX_NONE;
            }
        }
        const FQuat Tilt=FQuat::FindBetweenNormals(FVector::UpVector,Paw.Normal);
        const FQuat Flat=(Tilt*Paw.Heading).GetNormalized();
        const FVector Axis=Flat.RotateVector(RightCS);
        const FQuat Relative=Frame.GetRotation().Inverse();
        Leg.RollCS=(Relative*FQuat(Axis,Pitch)*Flat).GetNormalized();
        Leg.ToeCS=(Relative*FQuat(Axis,Pitch*.52f)*Flat).GetNormalized();
        const float Edge=(Pitch>0.f?13.5f:11.5f)*FMath::Abs(FMath::Sin(Pitch));
        const FVector Goal=Paw.Pad+Paw.Normal*((5.36f+Edge)*Scale)+FVector::UpVector*Lift;
        Leg.GoalCS=Frame.InverseTransformPosition(Goal);
    }
    const FVector Balance=RightCS*(1.55f*Transfer)-FVector::UpVector*(1.4f*Load);
    PelvisDelta=FMath::Lerp(PelvisDelta,Balance,1.-FMath::Exp(-24.*Dt));
}

void FGrizzlyHindStepNode::EvaluateSkeletalControl_AnyThread(FComponentSpacePoseContext& Output,
    TArray<FBoneTransform>& Out)
{
    using GrizzlySteps::Direction;
    if(!bReady || Weight<=0.f)return;
    const auto& Bones=Output.Pose.GetPose().GetBoneContainer();
    const auto HipIndex=Pelvis.GetCompactPoseIndex(Bones);
    const auto SpineIndex=Spine.GetCompactPoseIndex(Bones);
    FTransform Hip=Output.Pose.GetComponentSpaceTransform(HipIndex);
    const FTransform ChestBase=Output.Pose.GetComponentSpaceTransform(SpineIndex);
    FVector Delta=PelvisDelta;
    // A little weight transfer keeps the planted leg inside its physical
    // reach when the torso rises. Pin spine2 so authored claw paths stay intact.
    struct FK
    {
        FCompactPoseBoneIndex Index[5];
        FTransform Bone[5];
        double A,B,C;
        bool Toe;
    };
    FK Pose[2];
    double Lower=0.;
    for(int32 I=0;I<2;++I)
    {
        const auto& Leg=Legs[I];
        auto& P=Pose[I];
        P.Toe=Leg.Chain[4].IsValidToEvaluate(Bones);
        for(int32 J=0;J<(P.Toe?5:4);++J)
        {
            P.Index[J]=Leg.Chain[J].GetCompactPoseIndex(Bones);
            P.Bone[J]=Output.Pose.GetComponentSpaceTransform(P.Index[J]);
        }
        P.A=FVector::Dist(P.Bone[0].GetLocation(),P.Bone[1].GetLocation());
        P.B=FVector::Dist(P.Bone[1].GetLocation(),P.Bone[2].GetLocation());
        P.C=FVector::Dist(P.Bone[2].GetLocation(),P.Bone[3].GetLocation());
        if(FMath::Min3(P.A,P.B,P.C)<.01)return;
        const FVector Gap=P.Bone[0].GetLocation()+Delta-Leg.GoalCS;
        const double Free=FMath::Square((P.A+P.B+P.C)*.986)-Gap.SizeSquared2D();
        if(Free>0.)Lower=FMath::Min(Lower,FMath::Sqrt(Free)-Gap.Z);
    }
    Delta.Z+=FMath::Max(-5.5,Lower);
    Hip.AddToTranslation(Delta);
    Out.Emplace(HipIndex,Hip);
    Out.Emplace(SpineIndex,ChestBase);
    for(int32 I=0;I<2;++I)
    {
        const FLeg& Leg=Legs[I];
        const auto& P=Pose[I];
        const FVector Root=P.Bone[0].GetLocation()+Delta;
        const FVector Span=Leg.GoalCS-Root;
        const double D=FMath::Clamp(Span.Size(),FMath::Abs(P.A-P.B)+P.C+.05,(P.A+P.B+P.C)*.993);
        const FVector Down=Direction(Span,-FVector::UpVector);
        const FVector Paw=Root+Down*D;
        // Preserve the ankle's natural rearward angle. Rotate it only as far
        // toward the hip as required for a reachable, slightly flexed knee.
        FVector Back=Direction(Leg.RollCS.RotateVector(Leg.Hock),-Down);
        const double CosLimit=(D*D+P.C*P.C-FMath::Square((P.A+P.B)*.996))/(2.*D*P.C);
        if(FVector::DotProduct(Back,-Down)<CosLimit)
        {
            const FVector Perp=Direction(FVector::VectorPlaneProject(Back,Down),
                FVector::VectorPlaneProject(-ForwardCS,Down).GetSafeNormal());
            const double T=FMath::Clamp(CosLimit,-1.,1.);
            Back=-Down*T+Perp*FMath::Sqrt(1.-T*T);
        }
        const FVector Hock=Paw+Back*P.C;
        const FVector Axis=Direction(Hock-Root,Down);
        const double R=FVector::Dist(Hock,Root);
        const double Along=(P.A*P.A-P.B*P.B+R*R)/(2.*R);
        // Retain the authored lateral bend but never mirror the stifle in
        // a straight near-singular support pose.
        const FVector Guide=ForwardCS+Leg.Side*.1*RightCS;
        const FVector Pole=Direction(FVector::VectorPlaneProject(Guide,Axis),RightCS*Leg.Side);
        const FVector Authored=FVector::VectorPlaneProject(P.Bone[1].GetLocation()-P.Bone[0].GetLocation(),Axis);
        const FVector Bend=Direction(Pole+Authored.GetClampedToMaxSize(12.)*.045,Pole);
        const FVector Knee=Root+Axis*Along+Bend*FMath::Sqrt(FMath::Max(0.,P.A*P.A-Along*Along));
        const FVector Solved[4]={Root,Knee,Hock,Paw};
        for(int32 J=0;J<3;++J)
        {
            const FVector Before=(P.Bone[J+1].GetLocation()-P.Bone[J].GetLocation()).GetSafeNormal();
            const FVector After=(Solved[J+1]-Solved[J]).GetSafeNormal();
            FTransform Joint=P.Bone[J];
            Joint.SetLocation(Solved[J]);
            Joint.SetRotation((FQuat::FindBetweenNormals(Before,After)*Joint.GetRotation()).GetNormalized());
            Out.Emplace(P.Index[J],Joint);
        }
        FTransform Foot=P.Bone[3];
        Foot.SetLocation(Paw);
        Foot.SetRotation((Leg.RollCS*Leg.PawBind).GetNormalized());
        Out.Emplace(P.Index[3],Foot);
        if(P.Toe)
        {
            FTransform Toe=P.Bone[4].GetRelativeTransform(P.Bone[3])*Foot;
            Toe.SetRotation((Leg.ToeCS*Leg.ToeBind).GetNormalized());
            Out.Emplace(P.Index[4],Toe);
        }
    }
    Out.Sort([](const FBoneTransform& A,const FBoneTransform& B){return A.BoneIndex.GetInt()<B.BoneIndex.GetInt();});
}
