#include "SerpentIron.h"
#include "Animation/AnimNodeBase.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

namespace SerpentChain
{
    // Four nearest neck influences per attachment, sampled at authoring time.
    constexpr float Weights[][FSerpentIron::Drivers]={
    {0.046888687f,0.417330284f,0.389334852f,0.146446178f,0.000000000f},
    {0.025962216f,0.327180772f,0.444714935f,0.202142077f,0.000000000f},
    {0.007530994f,0.225883785f,0.488244050f,0.278341171f,0.000000000f},
    {0.000000000f,0.158861577f,0.494229614f,0.337431281f,0.009477528f},
    {0.000000000f,0.109825588f,0.461458828f,0.366499472f,0.062216112f},
    {0.000000000f,0.088536402f,0.439875861f,0.381234300f,0.090353437f},
    {0.000000000f,0.062227066f,0.404675861f,0.400970217f,0.132126855f},
    {0.000000000f,0.044533095f,0.371220928f,0.415045204f,0.169200772f},
    {0.000000000f,0.038359917f,0.355734777f,0.419758332f,0.186146974f},
    {0.000000000f,0.024819113f,0.311876031f,0.427938613f,0.235366243f},
    {0.000000000f,0.024793185f,0.311550220f,0.427491543f,0.236165052f},
    {0.000000000f,0.024562646f,0.308653276f,0.423516517f,0.243267561f},
    {0.000000000f,0.024155424f,0.303536141f,0.416495080f,0.255813355f},
    {0.000000000f,0.023665437f,0.297378976f,0.408046571f,0.270909017f},
    {0.000000000f,0.023120176f,0.290527261f,0.398645036f,0.287707527f},
    {0.000000000f,0.023060973f,0.289783321f,0.397624244f,0.289531462f},
    {0.000000000f,0.023288892f,0.292647334f,0.401554080f,0.282509695f},
    {0.000000000f,0.023741242f,0.298331549f,0.409353638f,0.268573570f},
    {0.000000000f,0.024180543f,0.303851785f,0.416928187f,0.255039485f},
    {0.000000000f,0.024561548f,0.308639483f,0.423497590f,0.243301379f},
    {0.000000000f,0.024793452f,0.311553572f,0.427496142f,0.236156834f},
    {0.000000000f,0.025912564f,0.315500174f,0.427296028f,0.231291235f},
    {0.000000000f,0.032744733f,0.338144788f,0.423280979f,0.205829500f}
    };
    static_assert(UE_ARRAY_COUNT(Weights)==FSerpentIron::Count);
    FVector Tangent(const FVector* Points,int32 I)
    {
        return (Points[FMath::Min(I+1,FSerpentIron::Count-1)]-Points[FMath::Max(I-1,0)]).GetSafeNormal();
    }
}

void FSerpentIron::Bind(const USkeletalMesh& Mesh)
{
    Ready=Initialized=false;
    const auto& Skeleton=Mesh.GetRefSkeleton();
    TArray<FTransform> Ref=Skeleton.GetRefBonePose();
    for(int32 I=1;I<Ref.Num();++I)
    {
        const int32 Parent=Skeleton.GetParentIndex(I);
        if(Parent!=INDEX_NONE) Ref[I]*=Ref[Parent];
    }
    static const FName DriversByName[]={TEXT("neck_02"),TEXT("neck_03"),TEXT("neck_04"),TEXT("neck_05"),TEXT("chest_lower")};
    for(int32 J=0;J<Drivers;++J)
    {
        DriverIds[J]=Skeleton.FindBoneIndex(DriversByName[J]);
        if(!Ref.IsValidIndex(DriverIds[J])) return;
        RefDrivers[J]=Ref[DriverIds[J]];
    }
    FVector Rest[Count];
    for(int32 I=0;I<Count;++I)
    {
        LinkIds[I]=Skeleton.FindBoneIndex(FName(*FString::Printf(TEXT("iron_%02d"),I)));
        if(!Ref.IsValidIndex(LinkIds[I])) return;
        RefLinks[I]=Ref[LinkIds[I]];
        Rest[I]=RefLinks[I].GetLocation();
        if(I>0) Pitch[I-1]=FVector::Distance(Rest[I],Rest[I-1]);
    }
    for(int32 I=0;I<Count;++I)
    {
        RestTangents[I]=SerpentChain::Tangent(Rest,I);
        FVector Radial=Rest[I]-RefDrivers[0].GetLocation();
        for(int32 J=1;J<Drivers;++J)
        {
            const FVector D=Rest[I]-FMath::ClosestPointOnSegment(Rest[I],RefDrivers[J-1].GetLocation(),RefDrivers[J].GetLocation());
            if(D.SizeSquared()<Radial.SizeSquared()) Radial=D;
        }
        GuideNormals[I]=FVector::VectorPlaneProject(Radial,RestTangents[I]).GetSafeNormal();
    }
    Ready=true;
}

void FSerpentIron::Prepare(USkeletalMeshComponent* Mesh,float Dt)
{
    USkeletalMesh* Asset=Mesh?Mesh->GetSkeletalMeshAsset():nullptr;
    Active=false;
    if(!Asset || Mesh->GetNetMode()==NM_DedicatedServer)
    {
        Initialized=false;
        return;
    }
    if(Bound.Get()!=Asset)
    {
        Bound=Asset;
        Bind(*Asset);
    }
    if(!Ready) return;
    const FTransform Next=Mesh->GetComponentTransform();
    if(Dt>.1f || FVector::DistSquared(Next.GetLocation(),Frame.GetLocation())>FMath::Square(160.))
        Initialized=false;
    Frame=Next;
    Seconds=FMath::Clamp(Dt,0.f,.1f);
    Active=true;
}

void FSerpentIron::Advance(const FVector* Targets,const FVector* Normals)
{
    if(!Initialized || FVector::DistSquared(Targets[Count-1],LastAnchors[Count-1])>FMath::Square(155.))
    {
        for(int32 I=0;I<Count;++I)
        {
            LastAnchors[I]=Points[I]=Targets[I];
            Speeds[I]=FVector::ZeroVector;
        }
        Initialized=true;
        return;
    }
    if(Seconds<=UE_SMALL_NUMBER) return;
    const int32 Steps=FMath::Clamp(FMath::CeilToInt(Seconds*120.-.0001),1,12);
    const double H=Seconds/Steps;
    const double Scale=Frame.GetScale3D().GetAbsMax();
    FVector Start[Count],Guide[Count];
    for(int32 S=1;S<=Steps;++S)
    {
        for(int32 I=0;I<Count;++I)
        {
            Start[I]=Points[I];
            Guide[I]=FMath::Lerp(LastAnchors[I],Targets[I],double(S)/Steps);
            const double Free=FMath::Max(0.,1.-I/8.);
            const FVector BaseVelocity=(Targets[I]-LastAnchors[I])/Seconds;
            Speeds[I]+=H*((Guide[I]-Points[I])*(1120.-1040.*Free)+(BaseVelocity-Speeds[I])*(25.-20.*Free)+FVector(0,0,-980.));
            Points[I]+=Speeds[I]*H;
        }
        // End 22 carries the clasp. The first eight rings progressively loosen.
        Points[Count-1]=Guide[Count-1];
        for(int32 Iter=0;Iter<9;++Iter)
        {
            // Limit adjacent deflection relative to the moving neck, not absolute
            // world curvature. This keeps the free end from folding back on a fast spin.
            for(int32 I=Count-2;I>=0;--I)
            {
                const FVector Offset=(Points[I]-Guide[I])-(Points[I+1]-Guide[I+1]);
                const double Limit=Scale*(1.23+1.02*FMath::Max(0.,1.-I/8.));
                Points[I]-=Offset-Offset.GetClampedToMaxSize(Limit);
            }
            for(int32 I=Count-2;I>=0;--I)
            {
                FVector D=Points[I]-Points[I+1];
                const double Share=I==Count-2 ? 1. : .57;
                D-=D.GetSafeNormal()*(Pitch[I]*Scale);
                Points[I]-=Share*D;
                Points[I+1]+=(1.-Share)*D;
            }
            for(int32 I=0;I<Count-1;++I)
            {
                // Moving one-sided contacts retain clearance over the branches and scales.
                FVector D=Points[I]-Guide[I];
                D+=Normals[I]*FMath::Max(0.,-.44*Scale-(D|Normals[I]));
                const double Free=FMath::Max(0.,1.-I/8.);
                Points[I]=Guide[I]+D.GetClampedToMaxSize(Scale*(1.4+14.5*Free*FMath::Sqrt(Free)));
            }
        }
        for(int32 I=0;I<Count;++I) Speeds[I]=((Points[I]-Start[I])/H).GetClampedToMaxSize(1750.*Scale);
    }
    for(int32 I=0;I<Count;++I) LastAnchors[I]=Targets[I];
}

void FSerpentIron::Apply(FComponentSpacePoseContext& Output)
{
    if(!Active) return;
    auto& Pose=Output.Pose;
    const FBoneContainer& Bones=Pose.GetPose().GetBoneContainer();
    FTransform Motion[Drivers];
    for(int32 J=0;J<Drivers;++J)
    {
        const auto Key=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(DriverIds[J]));
        if(Key.GetInt()==INDEX_NONE) {Initialized=false;return;}
        Motion[J]=RefDrivers[J].Inverse()*Pose.GetComponentSpaceTransform(Key);
    }
    FVector Targets[Count], Normals[Count];
    FQuat Rotation[Count];
    TArray<FCompactPoseBoneIndex,TInlineAllocator<Count>> Keys;
    for(int32 I=0;I<Count;++I)
    {
        const auto Key=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(LinkIds[I]));
        if(Key.GetInt()==INDEX_NONE) {Initialized=false;return;}
        Keys.Add(Key);
        FVector Center=FVector::ZeroVector;
        FQuat Q(0.,0.,0.,0.);
        for(int32 J=0;J<Drivers;++J)
        {
            const double W=SerpentChain::Weights[I][J];
            if(W<=0.) continue;
            Center+=Motion[J].TransformPosition(RefLinks[I].GetLocation())*W;
            const FQuat R=Motion[J].GetRotation();
            // All drivers use neck_04 as the same quaternion hemisphere.
            // W changes sign independently per bone during a 360-degree sweep.
            Q=Q+R*(((R|Motion[2].GetRotation())<0.) ? -W : W);
        }
        Rotation[I]=Q.GetNormalized();
        Targets[I]=Frame.TransformPosition(Center);
        Normals[I]=Frame.TransformVectorNoScale(Rotation[I].RotateVector(GuideNormals[I]));
    }
    Advance(Targets,Normals);
    Seconds=0.f; // repeated evaluation without a new PreUpdate must not integrate twice
    for(int32 I=0;I<Count;++I)
    {
        const FVector Aim=Frame.InverseTransformVectorNoScale(SerpentChain::Tangent(Points,I));
        const FQuat Tilt=FQuat::FindBetweenNormals(Rotation[I].RotateVector(RestTangents[I]),Aim);
        FTransform T=RefLinks[I];
        T.SetLocation(Frame.InverseTransformPosition(Points[I]));
        T.SetRotation((Tilt*Rotation[I]*RefLinks[I].GetRotation()).GetNormalized());
        Pose.SetComponentSpaceTransform(Keys[I],T);
    }
}
