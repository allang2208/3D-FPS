#include "LoadbearerChain.h"
#include "LoadbearerLord.h"
#include "Animation/AnimNodeBase.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"

void FLoadbearerChain::Bind(USkeletalMesh* Mesh)
{
    Bound=Mesh;
    bValid=bInitialized=false;
    const auto& Skeleton=Mesh->GetRefSkeleton();
    TArray<FTransform> Ref=Skeleton.GetRefBonePose();
    for(int32 I=1;I<Ref.Num();++I)
    {
        const int32 Parent=Skeleton.GetParentIndex(I);
        if(Parent!=INDEX_NONE) Ref[I]*=Ref[Parent];
    }
    ApronTop=Skeleton.FindBoneIndex(TEXT("apron_01"));
    ApronHem=Skeleton.FindBoneIndex(TEXT("apron_02"));
    if(Ref.IsValidIndex(ApronHem))
    {
        const FVector Edge[]={{-20.,-21.,9.},{-5.,-27.,7.5},{17.,-40.,10.},{-28.,-14.,20.}};
        for(int32 I=0;I<4;++I)HemSamples[I]=Ref[ApronHem].InverseTransformPosition(Edge[I]);
    }
    static const FName Parts[]={TEXT("pelvis"),TEXT("chest"),TEXT("thigh_l"),TEXT("calf_l"),TEXT("foot_l"),
        TEXT("thigh_r"),TEXT("calf_r"),TEXT("lowerarm_l"),TEXT("hand_l")};
    static_assert(UE_ARRAY_COUNT(Parts)==BodyCount);
    for(int32 I=0;I<BodyCount;++I)
    {
        BodyIds[I]=Skeleton.FindBoneIndex(Parts[I]);
        if(!Ref.IsValidIndex(BodyIds[I]))return;
    }
    for(int32 I=0;I<Links;++I)
    {
        LinkIds[I]=Skeleton.FindBoneIndex(FName(*FString::Printf(TEXT("chain_%02d"),I+1)));
        if(!Ref.IsValidIndex(LinkIds[I]))return;
    }
    for(int32 I=0;I<Links;++I)
    {
        const FTransform& T=Ref[LinkIds[I]];
        // Terminal bone has no child. Bind tail (133,-61,6) minus (115,15,10)
        // in the mesh's UE basis, with Blender Y reflected.
        const FVector Span=I+1<Links ? Ref[LinkIds[I+1]].GetLocation()-T.GetLocation() : FVector(18.,76.,-4.);
        Length[I]=Span.Size();
        if(Length[I]<1.)return;
        LocalAxes[I]=T.InverseTransformVectorNoScale(Span/Length[I]);
    }
    bValid=true;
}

void FLoadbearerChain::Prepare(ALoadbearerLord& Actor,float Dt)
{
    bLive=false;
    auto* Rig=Actor.GetMesh();
    auto* Mesh=Rig?Rig->GetSkeletalMeshAsset():nullptr;
    if(!Mesh || !Actor.HasLocalPresentation() || Actor.IsMonsterDead() ||
       !Rig->WasRecentlyRendered(.30f) || Rig->GetPredictedLODLevel()>1)
    {
        bInitialized=false;
        return;
    }
    if(Bound.Get()!=Mesh)Bind(Mesh);
    if(!bValid)return;
    const FTransform Current=Rig->GetComponentTransform();
    if(Dt>.12f || FVector::DistSquared(Current.GetLocation(),Frame.GetLocation())>FMath::Square(180.))
        bInitialized=false;
    Frame=Current;
    Delta=FMath::Clamp(Dt,0.f,.10f);
    bLive=true;
    ProbeDelay-=Delta;
    if(ProbeDelay<=0.f || !bInitialized)
    {
        ProbeDelay=.085f;
        FVector Start=bInitialized?Points[Links]:Actor.GetActorLocation();
        Start.Z=Actor.GetActorLocation().Z+24.;
        FCollisionObjectQueryParams Objects;
        Objects.AddObjectTypesToQuery(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(LoadbearerIronFloor),false,&Actor);
        FHitResult Hit;
        bFloor=Actor.GetWorld()->LineTraceSingleByObjectType(Hit,Start,Start-FVector::UpVector*500.,Objects,Query)
            && Hit.bBlockingHit && !Hit.bStartPenetrating && Hit.ImpactNormal.Z>.56;
        if(bFloor)
        {
            Ground=Hit.ImpactPoint;
            Normal=Hit.ImpactNormal.GetSafeNormal();
        }
    }
}

// Fold the animated rest shape out of the floor in deep crouches. The
// cloth solver still drives individual points. No cloth readback or traces.
void FLoadbearerChain::SupportApron(FComponentSpacePoseContext& Output)
{
    if(ApronTop<0 || ApronHem<0)return;
    auto& Pose=Output.Pose;
    const auto& Bones=Pose.GetPose().GetBoneContainer();
    const auto A=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(ApronTop));
    const auto B=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(ApronHem));
    if(A.GetInt()<0 || B.GetInt()<0)return;
    FTransform Upper=Pose.GetComponentSpaceTransform(A);
    FTransform Lower=Pose.GetComponentSpaceTransform(B);
    const FVector Axis=FVector::CrossProduct(FVector::RightVector,FVector::UpVector);
    const FVector Hinge=Upper.GetLocation();
    const FVector Arm=Lower.GetLocation()-Hinge;
    auto Lowest=[&](double Angle)
    {
        const FVector End=Hinge+FQuat(Axis,.35*Angle).RotateVector(Arm);
        const FQuat Q=FQuat(Axis,Angle)*Lower.GetRotation();
        double Height=End.Z;
        for(const FVector& Local:HemSamples)
            Height=FMath::Min(Height,End.Z+Q.RotateVector(Local).Z);
        return Height;
    };
    double Required=0.;
    if(Lowest(0.)<4.)
    {
        double Lo=0.,Hi=1.42;
        for(int32 I=0;I<8;++I)
        {
            const double Mid=(Lo+Hi)*.5;
            if(Lowest(Mid)<4.)Lo=Mid;
            else Hi=Mid;
        }
        Required=Hi;
    }
    ApronAngle=bInitialized ? FMath::Max(Required,ApronAngle-4.5*Delta) : Required;
    if(ApronAngle<.0001)return;
    const FQuat Bend(Axis,.35*ApronAngle);
    Upper.SetRotation((Bend*Upper.GetRotation()).GetNormalized());
    Lower.SetLocation(Hinge+Bend.RotateVector(Arm));
    Lower.SetRotation((FQuat(Axis,ApronAngle)*Lower.GetRotation()).GetNormalized());
    Pose.SetComponentSpaceTransform(A,Upper);
    Pose.SetComponentSpaceTransform(B,Lower);
}

void FLoadbearerChain::Apply(FComponentSpacePoseContext& Output)
{
    if(!bLive)return;
    SupportApron(Output);
    auto& Pose=Output.Pose;
    const FBoneContainer& Bones=Pose.GetPose().GetBoneContainer();
    FVector Body[BodyCount];
    for(int32 I=0;I<BodyCount;++I)
    {
        const auto Key=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(BodyIds[I]));
        if(Key.GetInt()==INDEX_NONE){bInitialized=false;return;}
        Body[I]=Frame.TransformPosition(Pose.GetComponentSpaceTransform(Key).GetLocation());
    }
    TArray<FCompactPoseBoneIndex,TInlineAllocator<Links>> Keys;
    FTransform Original[Links];
    FVector Guide[Links+1];
    const double Scale=Frame.GetScale3D().GetAbsMax();
    for(int32 I=0;I<Links;++I)
    {
        const auto Key=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(LinkIds[I]));
        if(Key.GetInt()==INDEX_NONE){bInitialized=false;return;}
        Keys.Add(Key);
        Original[I]=Pose.GetComponentSpaceTransform(Key);
        Guide[I]=Frame.TransformPosition(Original[I].GetLocation());
    }
    Guide[Links]=Guide[Links-1]+Frame.TransformVectorNoScale(
        Original[Links-1].TransformVectorNoScale(LocalAxes[Links-1]))*(Length[Links-1]*Scale);
    if(!bInitialized || FVector::DistSquared(Guide[0],Points[0])>FMath::Square(145.*Scale))
    {
        for(int32 I=0;I<=Links;++I){Points[I]=Guide[I];Velocity[I]=FVector::ZeroVector;}
        bInitialized=true;
    }
    if(Delta>UE_SMALL_NUMBER)
    {
        const int32 Steps=FMath::Clamp(FMath::CeilToInt(Delta*120.f-.0001f),1,12);
        const double H=double(Delta)/Steps;
        const FVector Anchor=Points[0];
        const FVector Outside=Frame.TransformVectorNoScale(FVector::ForwardVector);
        const double Damping=FMath::Exp(-5.4*H);
        auto Collide=[&](FVector& X,int32 A,int32 B,double Radius)
        {
            const FVector Pivot=FMath::ClosestPointOnSegment(X,Body[A],Body[B]);
            const FVector D=X-Pivot;
            if(D.SizeSquared()<FMath::Square(Radius*Scale))
                X=Pivot+D.GetSafeNormal(UE_SMALL_NUMBER,Outside)*(Radius*Scale);
        };
        for(int32 Step=1;Step<=Steps;++Step)
        {
            FVector Prev[Links+1];
            Points[0]=FMath::Lerp(Anchor,Guide[0],double(Step)/Steps);
            for(int32 I=1;I<=Links;++I)
            {
                Prev[I]=Points[I];
                // Strong damping, gravity and only a weak guide spring. The far end is heavier.
                const FVector Accel=FVector(0.,0.,-980.)+(Guide[I]-Points[I])*(I<3?12.:5.);
                Points[I]+=Velocity[I]*(Damping*H)+Accel*(H*H);
            }
            for(int32 Pass=0;Pass<7;++Pass)
            {
                for(int32 I=1;I<=Links;++I)
                {
                    const FVector D=Points[I]-Points[I-1];
                    const FVector Correction=D-D.GetSafeNormal(UE_SMALL_NUMBER,FVector::DownVector)*(Length[I-1]*Scale);
                    const double Share=I==1?0.:(I==Links?.60:.5);
                    Points[I-1]+=Correction*Share;
                    Points[I]-=Correction*(1.-Share);
                }
                if(Pass==2 || Pass==5 || Pass==6)
                {
                    for(int32 I=1;I<=Links;++I)
                    {
                        FVector& X=Points[I];
                        Collide(X,0,1,58.);
                        Collide(X,2,3,32.);Collide(X,3,4,26.);
                        Collide(X,5,6,31.);Collide(X,7,8,27.);
                        if(bFloor)X+=Normal*FMath::Max(0.,9.*Scale-((X-Ground)|Normal));
                    }
                }
            }
            // Final forward projection prevents elastic links on a fast weapon or jump takeoff.
            for(int32 I=1;I<=Links;++I)
            {
                const double L=Length[I-1]*Scale;
                const FVector Parent=Points[I-1];
                FVector& X=Points[I];
                X=Parent+(X-Parent).GetSafeNormal(UE_SMALL_NUMBER,FVector::DownVector)*L;
                if(bFloor && ((X-Ground)|Normal)<9.*Scale)
                {
                    const double Rise=FMath::Clamp(9.*Scale-((Parent-Ground)|Normal),-L,L);
                    const FVector Tangent=FVector::VectorPlaneProject(X-Parent,Normal).GetSafeNormal(UE_SMALL_NUMBER,
                        FVector::VectorPlaneProject(Guide[I]-Guide[I-1],Normal).GetSafeNormal(UE_SMALL_NUMBER,Outside));
                    X=Parent+Normal*Rise+Tangent*FMath::Sqrt(FMath::Max(0.,L*L-Rise*Rise));
                }
                Velocity[I]=((X-Prev[I])/H).GetClampedToMaxSize(1150.*Scale);
                if(bFloor && ((X-Ground)|Normal)<9.6*Scale)
                    Velocity[I]=FVector::VectorPlaneProject(Velocity[I],Normal)*FMath::Exp(-18.*H);
            }
        }
        Delta=0.f;
    }
    for(int32 I=0;I<Links;++I)
    {
        FTransform T=Original[I];
        const FVector From=T.TransformVectorNoScale(LocalAxes[I]);
        const FVector To=Frame.InverseTransformVectorNoScale(Points[I+1]-Points[I]).GetSafeNormal(UE_SMALL_NUMBER,From);
        T.SetRotation((FQuat::FindBetweenNormals(From,To)*T.GetRotation()).GetNormalized());
        T.SetLocation(Frame.InverseTransformPosition(Points[I]));
        Pose.SetComponentSpaceTransform(Keys[I],T);
    }
}
