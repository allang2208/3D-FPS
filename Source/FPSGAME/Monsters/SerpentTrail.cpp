#include "SerpentTrail.h"
#include "ChestSerpentElite.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/World.h"

FVector FSerpentTrail::Sample(double Distance) const
{
    for (int32 I=1; I<History.Num(); ++I)
    {
        const FVector D=History[I]-History[I-1];
        const double Len=D.Size2D();
        if (Len>0.01 && Distance<=Len) return History[I-1]+D*(Distance/Len);
        Distance-=Len;
    }
    const FVector Last=History.Last();
    const FVector Dir=History.Num()>1 ? (Last-History[History.Num()-2]).GetSafeNormal2D() : -FVector::ForwardVector;
    return Last+Distance*Dir;
}

void FSerpentTrail::Prepare(AChestSerpentElite& Snake, bool Walk, float Blend, float Dt)
{
    auto* Mesh=Snake.GetMesh();
    if(Snake.IsEmerging())
    {
        // Reveal has 120 Hz chain motion baked on the packed/expanding bones.
        // Never apply full-size run-time link constraints to the folded silhouette.
        Iron.Prepare(nullptr,Dt);
        History.Reset();
        Weight=0;
        return;
    }
    Iron.Prepare(Mesh,Dt);
    Weight=0;
    if (!Mesh || (!Walk && Snake.State!=ENurseState::Idle) || !Snake.GetCharacterMovement()->IsMovingOnGround())
    {
        History.Reset();
        return;
    }
    const FVector Here=Snake.GetActorLocation()-FVector::UpVector*Snake.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const FVector Rear=-Snake.GetActorForwardVector();
    const FTransform Frame=Mesh->GetComponentTransform();
    Back=Frame.InverseTransformVectorNoScale(Rear).GetSafeNormal2D();
    const bool Reset=History.Num()<2 || FVector::Dist(History[0],Here)>125;
    if (Reset)
    {
        History.Reset();
        History.Add(Here);
        for (int I=1; I<=42; ++I) History.Add(Here+Rear*(10.*I));
        ProbeDelay=0;
    }
    else
    {
        if (FVector::Dist2D(Here,History[1])>12)
            History.Insert(Here,0);
        else History[0]=Here;
        if (History.Num()>52) History.SetNum(52,EAllowShrinking::No);
    }
    if (Indices.Num()!=20)
    {
        Indices.Reset();
        for (int I=0; I<20; ++I)
        {
            const int32 Index=Mesh->GetBoneIndex(FName(*(I<14 ? FString::Printf(TEXT("body_%02d"),I+1) : FString::Printf(TEXT("tail_%02d"),I-13))));
            if (Index==INDEX_NONE) { Indices.Reset(); return; }
            Indices.Add(Index);
        }
    }
    Moving=Walk;
    Weight=Blend;
    const float Ratio=Snake.GetVelocity().Size2D()/FMath::Max(1.f,Snake.AnimationWalkSpeed);
    Amplitude=FMath::FInterpTo(Amplitude,FMath::Clamp(.38f+.62f*Ratio,.38f,1.2f),Dt,8.f);
    // Use actual travelled distance. Smooth corners over roughly one body diameter.
    for (int I=0; I<20; ++I)
    {
        const double D=27.+17.45*I;
        const FVector P=Walk ? (Sample(D-20)+2.*Sample(D)+Sample(D+20))*.25 : Here+Rear*D;
        Targets[I]=Frame.InverseTransformPosition(P);
    }
    ProbeDelay-=Dt;
    if (ProbeDelay>0) return;
    ProbeDelay=.05f;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ChestSerpentFloor),false,&Snake);
    Q.AddIgnoredActor(&Snake);
    const FVector Up=FVector::UpVector;
    // Probe the previous posed belly, including lateral swing, then interpolate between stations.
    double LastFloor=Here.Z;
    for (int I=0; I<20; I+=2)
    {
        const int J=I==18 ? 19 : I;
        FVector P=Frame.TransformPosition(Targets[J]);
        if (!Reset)
        {
            const FVector Last=Mesh->GetBoneTransform(Indices[J]).GetLocation();
            if (FVector::Dist2D(Last,P)<85) { P.X=Last.X; P.Y=Last.Y; }
        }
        FHitResult Hit;
        // Walk the profile from head to tail so a long ramp cannot leave the probe range.
        P.Z=LastFloor;
        double H=LastFloor-Here.Z;
        if (Snake.GetWorld()->LineTraceSingleByChannel(Hit,P+Up*72,P-Up*85,ECC_Visibility,Q)
            && Snake.GetCharacterMovement()->IsWalkable(Hit)
            && FMath::Abs(Hit.ImpactPoint.Z-LastFloor)<(J==19 ? 62. : 45.))
            H=Hit.ImpactPoint.Z-Here.Z;
        LastFloor=Here.Z+H;
        Heights[J]=Reset ? H : FMath::Lerp(Heights[J],H,.65);
        const int Start=J==19 ? 16 : J-2;
        if (Start>=0)
            for (int K=Start+1;K<J;++K)
                Heights[K]=FMath::Lerp(Heights[Start],Heights[J],double(K-Start)/(J-Start));
    }
}

void FSerpentTrail::Apply(FComponentSpacePoseContext& Output) const
{
    if (Weight<=0 || Indices.Num()!=20) return;
    auto& Pose=Output.Pose;
    const FBoneContainer& Bones=Pose.GetPose().GetBoneContainer();
    TArray<FCompactPoseBoneIndex,TInlineAllocator<20>> Keys;
    FTransform Original[20];
    for (int I=0; I<20; ++I)
    {
        const auto Key=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Indices[I]));
        if (Key.GetInt()==INDEX_NONE) return;
        Keys.Add(Key);
        Original[I]=Pose.GetComponentSpaceTransform(Key);
    }
    const FVector Up=FVector::UpVector;
    FVector Pos=Original[0].GetLocation()+Up*FMath::Clamp(Heights[0],-14.,14.);
    FVector Previous=Back;
    FQuat Delta=FQuat::Identity;
    for (int I=0; I<20; ++I)
    {
        FTransform Goal=Original[I];
        Goal.SetLocation(Pos);
        if (I<19)
        {
            const FVector Seg=Original[I+1].GetLocation()-Original[I].GetLocation();
            const double Len=Seg.Size();
            if (Len<.01) return;
            FVector Dir=Seg.GetSafeNormal2D();
            if (Moving)
            {
                const FVector Course=(Targets[I+1]-Targets[I]).GetSafeNormal2D(UE_SMALL_NUMBER,Previous);
                const FVector Aim=(Targets[I+1]-Pos).GetSafeNormal2D(UE_SMALL_NUMBER,Course);
                const FVector Heading=(Course*.78+Aim*.22).GetSafeNormal2D();
                const double Wave=FMath::Atan2((Back^Dir).Z,Back|Dir)*Amplitude;
                const FVector Wish=FQuat(Up,Wave).RotateVector(Heading);
                const double Turn=FMath::Atan2((Previous^Wish).Z,Previous|Wish);
                Dir=FQuat(Up,FMath::Clamp(Turn,-.38,.38)).RotateVector(Previous);
                Previous=Dir;
            }
            const double Z=FMath::Clamp(Original[I+1].GetLocation().Z+Heights[I+1]-Pos.Z,-Len*.79,Len*.79);
            const FVector Step=Dir*FMath::Sqrt(Len*Len-Z*Z)+Up*Z;
            Delta=FQuat::FindBetweenNormals(Seg/Len,Step/Len);
            Pos+=Step;
        }
        Goal.SetRotation((Delta*Original[I].GetRotation()).GetNormalized());
        FTransform Result;
        Result.Blend(Original[I],Goal,Weight);
        Pose.SetComponentSpaceTransform(Keys[I],Result);
    }
}

void FSerpentSpaceConversion::EvaluateComponentSpace_AnyThread(FComponentSpacePoseContext& Output)
{
    FAnimNode_ConvertLocalToComponentSpace::EvaluateComponentSpace_AnyThread(Output);
    if (Trail)
    {
        Trail->Apply(Output);
        Trail->Iron.Apply(Output);
    }
}
