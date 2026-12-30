#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterGroundSupport.h"
#include "NightWardenMonster.h"
#include "HeQueMonster.h"
#include "M66IncineratorMonster.h"
#include "RootCrownRigPreview.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"

// Cosmetic support, evaluated on the game thread after the authored pose.
// Never write the attack clock, character transform or damage sampling chain.
struct FMonsterStridePose
{
    struct FFoot
    {
        int32 Bone[5]={};
        int32 Count=0,Group=0;
        bool bVirtualTip=false;
        FVector TipLocal=FVector::ZeroVector;
        FVector Point(const TArray<FTransform>& Pose,int32 Joint) const
        {
            if(bVirtualTip && Joint==Count-1)return Pose[Bone[Joint-1]].TransformPosition(TipLocal);
            return Pose[Bone[Joint]].GetLocation();
        }
        TArray<int32> Children;
        FVector Plant=FVector::ZeroVector,Start=FVector::ZeroVector,Landing=FVector::ZeroVector;
        float Reach=0.f,Phase=1.f,Seconds=.17f,Lift=0.f;
    };
    TWeakObjectPtr<USkeletalMesh> Asset;
    TArray<FFoot> Feet;
    FVector Last=FVector::ZeroVector;
    double Stamp=-1.;
    int32 Next=0;
    float FilteredSpeed=0,Blend=0;

    void Bind(const ACharacter& Owner,USkeletalMesh* Skin)
    {
        Asset=Skin;
        Feet.Reset();
        const auto& Ref=Skin->GetRefSkeleton();
        auto Add=[&](FName Foot,int32 Group,int32 Count,FName Upper=NAME_None)
        {
            int32 Index=Ref.FindBoneIndex(Foot);
            if(Index==INDEX_NONE)return;
            FFoot Data;
            Data.Count=Count;
            Data.Group=Group;
            for(int32 J=Count-1;J>=0;--J)
            {
                if(Index<=0)return;
                Data.Bone[J]=Index;
                Index=Ref.GetParentIndex(Index);
            }
            if(!Upper.IsNone() && Ref.GetBoneName(Data.Bone[0])!=Upper)return;
            for(const auto& Other:Feet)
                for(int32 A=0;A<Other.Count;++A)
                    for(int32 B=0;B<Count;++B)
                        if(Other.Bone[A]==Data.Bone[B])return;
            for(int32 K=Data.Bone[Count-1]+1;K<Ref.GetNum();++K)
                if(Ref.BoneIsChildOf(K,Data.Bone[Count-1]))Data.Children.Add(K);
            Feet.Add(MoveTemp(Data));
        };
        if(Owner.IsA<ANightWardenMonster>()){Add(TEXT("Bone_008"),0,3);Add(TEXT("Bone_013"),1,3);}
        else if(Owner.IsA<AHeQueMonster>()){Add(TEXT("Bone_006"),0,3);Add(TEXT("Bone_013"),1,3);}
        else if(Owner.IsA<AM66IncineratorMonster>()){Add(TEXT("Bone_010"),0,3);Add(TEXT("Bone_015"),1,3);}
        else if(Owner.IsA<ARootCrownRigPreview>())
        {
            Add(TEXT("Bone_002"),0,3);Add(TEXT("Bone_005"),1,3);Add(TEXT("Bone_009"),0,3);
        }
        else
        {
            for(int32 I=0;I<2;++I)
            {
                const FString Side=I==0?TEXT("l"):TEXT("r");
                const FString Full=I==0?TEXT("Left"):TEXT("Right");
                auto Name=[&](const TCHAR* Base){return FName(*(FString(Base)+Side));};
                const int32 Before=Feet.Num();
                // Cervid forehooves, mantis blades and attacking forelimbs
                // stay entirely on their original contact tracks.
                Add(Name(TEXT("hind_hoof_")),I,5,Name(TEXT("hind_thigh_")));
                Add(Name(TEXT("hindfoot_")),I,4,Name(TEXT("thigh_")));
                Add(Name(TEXT("rear_palm_")),I,3,Name(TEXT("rear_upper_")));
                const FString Canine=I==0?TEXT("Wolf_-L-"):TEXT("Wolf_-R-");
                Add(FName(*(Canine+TEXT("Foot"))),I,4,FName(*(Canine+TEXT("Thigh"))));
                Add(Name(TEXT("rear_toe_")),I,4,Name(TEXT("thigh_")));
                Add(Name(TEXT("foot_")),I,4,Name(TEXT("hip_")));
                Add(Name(TEXT("foot_")),I,3,Name(TEXT("thigh_")));
                Add(Name(TEXT("foot_")),I,4,Name(TEXT("thigh_")));
                Add(FName(*(Full+TEXT("Foot"))),I,3,FName(*(Full+TEXT("UpLeg"))));
                Add(FName(*(TEXT("mixamorig_")+Full+TEXT("Foot"))),I,3,FName(*(TEXT("mixamorig_")+Full+TEXT("UpLeg"))));
                if(Feet.Num()!=Before)continue;
                // Rear support only for the ten-limbed congregation. Its
                // first two pairs are used as weapons by the flurry.
                for(int32 Leg=3;Leg<=5;++Leg)
                    Add(FName(*FString::Printf(TEXT("leg_%s%d_foot"),*Side,Leg)),(I+Leg)%2,3);
                for(int32 Leg=1;Leg<=4;++Leg)
                    Add(FName(*FString::Printf(TEXT("leg_%02d_%s_foot"),Leg,*Side)),(I+Leg)%2,3);
            }
        }
        // M14 has no third bone at the radial ground contact. The endpoint
        // follows the same rest-space convention as MonsterSurfaceGroundingNode.
        if(Feet.IsEmpty() && Ref.FindBoneIndex(TEXT("rootfan_00"))!=INDEX_NONE)
        {
            auto BindPose=Ref.GetRefBonePose();
            for(int32 K=0;K<BindPose.Num();++K)
                if(Ref.GetParentIndex(K)!=INDEX_NONE)BindPose[K]*=BindPose[Ref.GetParentIndex(K)];
            for(int32 K=0;K<8;++K)
            {
                const int32 A=Ref.FindBoneIndex(FName(*FString::Printf(TEXT("rootfan_%02d"),K)));
                const int32 B=Ref.FindBoneIndex(FName(*FString::Printf(TEXT("roottoe_%02d"),K)));
                if(A<0 || B<0 || Ref.GetParentIndex(B)!=A)continue;
                auto& Leg=Feet.AddDefaulted_GetRef();
                Leg.Bone[0]=A;Leg.Bone[1]=B;Leg.Count=3;Leg.Group=K%2;
                const FVector Radial=(BindPose[B].GetLocation()-BindPose[A].GetLocation()).GetSafeNormal2D();
                Leg.TipLocal=BindPose[B].InverseTransformVector(Radial*46.-FVector::UpVector*8.5);
                Leg.bVirtualTip=true;
            }
        }
        if(Feet.IsEmpty() && Ref.FindBoneIndex(TEXT("tendril_00_base"))!=INDEX_NONE)
            for(int32 K=0;K<32;++K)
            {
                const FString Base=FString::Printf(TEXT("tendril_%02d_"),K);
                Add(FName(*(Base+TEXT("tip"))),K%2,3,FName(*(Base+TEXT("base"))));
            }
        if(Feet.Num()<2)Feet.Reset();
        Stamp=-1.;
    }

    static void PlaceLeg(TArray<FTransform>& Pose,FFoot& Foot,const FVector& Target,float Weight)
    {
        const int32 End=Foot.Count-1;
        FVector Points[5],Rest[5];
        double Length[4],Reach=0.;
        for(int32 I=0;I<=End;++I)
        {
            Points[I]=Rest[I]=Foot.Point(Pose,I);
            if(!I)continue;
            Length[I-1]=FVector::Dist(Points[I-1],Points[I]);
            if(Length[I-1]<.1)return;
            Reach+=Length[I-1];
        }
        const FVector Goal=Rest[0]+(FMath::Lerp(Rest[End],Target,double(Weight))-Rest[0]).GetClampedToMaxSize(Reach*.998);
        if(FVector::DistSquared(Goal,Rest[End])<.002)return;
        // Seed from the current knee/hock each frame, retaining the authored
        // pole and every segment length. Only the planted leg is modified.
        for(int32 K=0;K<10;++K)
        {
            Points[End]=Goal;
            for(int32 J=End-1;J>=0;--J)
                Points[J]=Points[J+1]+(Points[J]-Points[J+1]).GetSafeNormal(UE_DOUBLE_SMALL_NUMBER,
                    (Rest[J]-Rest[J+1]).GetSafeNormal())*Length[J];
            Points[0]=Rest[0];
            for(int32 J=1;J<=End;++J)
                Points[J]=Points[J-1]+(Points[J]-Points[J-1]).GetSafeNormal(UE_DOUBLE_SMALL_NUMBER,
                    (Rest[J]-Rest[J-1]).GetSafeNormal())*Length[J-1];
            if(FVector::DistSquared(Points[End],Goal)<.01)break;
        }
        for(int32 I=0;I<End;++I)
        {
            auto& Bone=Pose[Foot.Bone[I]];
            const FQuat Align=FQuat::FindBetweenNormals((Rest[I+1]-Rest[I]).GetSafeNormal(),
                (Points[I+1]-Points[I]).GetSafeNormal());
            Bone.SetLocation(Points[I]);
            Bone.SetRotation((Align*Bone.GetRotation()).GetNormalized());
        }
        if(Foot.bVirtualTip)return;
        const FVector Translation=Points[End]-Rest[End];
        Pose[Foot.Bone[End]].AddToTranslation(Translation);
        for(int32 Index:Foot.Children)Pose[Index].AddToTranslation(Translation);
    }

    void Animate(ACharacter* Character,USkeletalMeshComponent* Mesh,TArray<FTransform>& Pose,double Time,float Left)
    {
        auto* Skin=Mesh->GetSkeletalMeshAsset();
        if(!Skin || Skin->GetRefSkeleton().GetNum()!=Pose.Num())return;
        if(Asset.Get()!=Skin)Bind(*Character,Skin);
        if(Feet.IsEmpty())return;
        const auto& Frame=Mesh->GetComponentTransform();
        const FVector Delta=(Frame.GetLocation()-Last)*FVector(1,1,0);
        const bool Reset=Stamp<0. || Time-Stamp>.20 || Time<Stamp || Delta.SizeSquared()>FMath::Square(115.);
        const float Dt=Reset?0.f:FMath::Clamp(float(Time-Stamp),0.f,.1f);
        if(!Reset && Dt<SMALL_NUMBER)return;
        Last=Frame.GetLocation();
        Stamp=Time;
        const double Scale=FMath::Max(.01,Frame.GetScale3D().GetAbsMax());
        if(Reset)
        {
            Next=0;FilteredSpeed=Blend=0.f;
            for(auto& Foot:Feet)
            {
                Foot.Plant=Frame.TransformPosition(Foot.Point(Pose,Foot.Count-1));
                Foot.Phase=1.f;
                Foot.Reach=0.f;
                for(int32 J=1;J<Foot.Count;++J)
                    Foot.Reach+=float(Scale*FVector::Dist(Foot.Point(Pose,J),Foot.Point(Pose,J-1)));
            }
            return;
        }
        const FVector Direction=Delta.GetSafeNormal2D();
        const float Speed=float(Delta.Size2D())/Dt;
        FilteredSpeed=FMath::Lerp(FilteredSpeed,Speed,1.f-FMath::Exp(-26.f*Dt));
        const bool Active=FilteredSpeed>12.f && Left>.075f;
        Blend=FMath::FInterpConstantTo(Blend,Active?1.f:0.f,Dt,Active?18.f:10.f);
        const float Strength=Blend*FMath::SmoothStep(0.f,.10f,Left);
        if(Strength<.001f)return;
        const bool Start=Active && Speed>10.f && !Feet.ContainsByPredicate([](const FFoot& Leg){return Leg.Phase<1.f;});
        if(Start)
        {
            for(auto& Leg:Feet)
            {
                if(Leg.Group!=Next)continue;
                const float Step=FMath::Clamp(Leg.Reach*.47f,22.f,82.f);
                Leg.Seconds=FMath::Clamp(Step/FMath::Max(90.f,FilteredSpeed),.105f,.205f);
                Leg.Phase=0.f;
                Leg.Start=Leg.Plant;
                Leg.Lift=FMath::Clamp(Step*.23f,4.f,18.f)*FMath::Clamp(FilteredSpeed/175.f,.35f,1.f);
            }
            Next=1-Next;
        }
        for(auto& Leg:Feet)
        {
            const FVector Raw=Frame.TransformPosition(Leg.Point(Pose,Leg.Count-1));
            const float Limit=FMath::Clamp(Leg.Reach*.40f,19.f,69.f);
            FVector Aim=Leg.Plant;
            if(Leg.Phase<1.f)
            {
                Leg.Phase=FMath::Min(1.f,Leg.Phase+Dt/Leg.Seconds);
                const float T=Leg.Phase;
                const float Horizon=FMath::Min(FMath::Max(0.f,Left-.10f),Leg.Seconds*(1.4f-T));
                const FVector Predicted=Raw+Direction*FMath::Min(Limit,FilteredSpeed*Horizon);
                if(T<.85f || T<=Dt/Leg.Seconds+.001f)Leg.Landing=Predicted;
                Aim=FMath::Lerp(Leg.Start,Leg.Landing,FMath::SmoothStep(.02f,.98f,T));
                Aim.Z=FMath::Max(Aim.Z,Raw.Z)+Leg.Lift*16.*FMath::Square(T*(1.f-T));
                if(T>=1.f)Leg.Plant=Leg.Landing;
            }
            // Terrain support and intentional lifts (kicks, steps over debris)
            // remain upstream. Never drag a lifted foot down to a planar lock.
            const double Offset=FMath::Abs(Raw.Z-Leg.Plant.Z);
            if(Offset>Limit*.9 && Leg.Phase>=1.f){Leg.Plant=Raw;continue;}
            const FVector D=(Aim-Raw)*FVector(1,1,0);
            Aim=Raw+D.GetClampedToMaxSize(Limit)+FVector(0,0,FMath::Clamp(Aim.Z-Raw.Z,0.,double(Leg.Lift)));
            // A root fan or tendril ring has many simultaneous support tips.
            // Keep the radial ripple low instead of imitating a tall biped gait.
            const float Amount=Feet.Num()>10 || Leg.bVirtualTip ? .46f : 1.f;
            PlaceLeg(Pose,Leg,Frame.InverseTransformPosition(Aim),Strength*Amount);
        }
    }
};

#if WITH_EDITOR
int32 MonsterMeleeSpacing::SupportCount(const ACharacter& Owner,USkeletalMesh* Skin)
{
    if(!Skin || !Owner.GetMesh()->IsA<UMonsterCorpseMeshComponent>())return 0;
    FMonsterStridePose Data;
    Data.Bind(Owner,Skin);
    // Exercise the selected support chains without ticking a game or changing
    // a mesh asset. No bone may stretch when the foot is lifted or planted.
    const auto& Ref=Skin->GetRefSkeleton();
    auto Rest=Ref.GetRefBonePose();
    for(int32 I=0;I<Rest.Num();++I)
        if(Ref.GetParentIndex(I)!=INDEX_NONE)Rest[I]*=Rest[Ref.GetParentIndex(I)];
    for(auto& Foot:Data.Feet)
    {
        const FVector Base=Foot.Point(Rest,Foot.Count-1);
        for(const FVector Shift:{FVector(18,0,10),FVector(0,-15,0),FVector(-12,14,4)})
        {
            auto Pose=Rest;
            FMonsterStridePose::PlaceLeg(Pose,Foot,Base+Shift,1.f);
            for(int32 J=1;J<Foot.Count;++J)
            {
                const double L0=FVector::Dist(Foot.Point(Rest,J-1),Foot.Point(Rest,J));
                const double L1=FVector::Dist(Foot.Point(Pose,J-1),Foot.Point(Pose,J));
                if(Foot.Point(Pose,J).ContainsNaN() || FMath::Abs(L0-L1)>.03)return -1;
            }
        }
    }
    return Data.Feet.Num();
}
#endif

void UMonsterCorpseMeshComponent::ApplyMeleeStride()
{
    auto* Character=Cast<ACharacter>(GetOwner());
    if(!Character || Character->GetMesh()!=this || !GetWorld() || !GetWorld()->IsGameWorld() ||
        GetNetMode()==NM_DedicatedServer || bPauseAnims || IsSimulatingPhysics())return;
    auto* Combat=StrideCombat.Get();
    if(!Combat)
    {
        Combat=Character->FindComponentByClass<UMonsterCombatComponent>();
        StrideCombat=Combat;
    }
    if(!Combat || Combat->MeleeStrideUntil<=0.f)return;
    const auto* State=GetWorld()->GetGameState();
    const double Now=State?State->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
    const float Left=float(Combat->MeleeStrideUntil-Now);
    if(Left<=0.f || !WasRecentlyRendered(.35f) || !Character->GetCharacterMovement()->IsMovingOnGround() ||
        Combat->IsDead() || Combat->IsControlled() || !Combat->IsBusy())
    {
        if(StridePose)StridePose->Stamp=-1.;
        return;
    }
    if(!StridePose)StridePose=MakeShared<FMonsterStridePose>();
    StridePose->Animate(Character,this,GetEditableComponentSpaceTransforms(),Now,Left);
}
