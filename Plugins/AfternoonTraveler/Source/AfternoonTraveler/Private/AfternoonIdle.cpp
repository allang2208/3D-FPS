#include "AfternoonVisitor.h"
#include "AfternoonHandSupport.h"
#include "Animation/AnimSingleNodeInstanceProxy.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"

namespace
{
struct FAfternoonPose final : FAnimSingleNodeInstanceProxy
{
    explicit FAfternoonPose(UAnimInstance* Owner) : FAnimSingleNodeInstanceProxy(Owner) {}
    FVector2D Look=FVector2D::ZeroVector;
    bool bReveal=false;
    uint16 EverydaySkeleton=0;
    TArray<FTransform> LastEveryday;
    FAfternoonHandSupport Support;
    float Tilt=0.f, Nod=0.f, T=10.f, Phase=0.f;

    // Uneven beats. The return stroke is smaller and the wrist settles last.
    static float Wave(float Time)
    {
        constexpr float Keys[]={.37f,.73f,1.09f,1.48f,1.80f,2.12f,2.48f};
        constexpr float Angle[]={-.12f,-.96f,.94f,-.69f,.55f,-.22f,.0f};
        for (int32 I=1;I<UE_ARRAY_COUNT(Keys);++I)
            if (Time<Keys[I]) return FMath::Lerp(Angle[I-1],Angle[I],FMath::SmoothStep(Keys[I-1],Keys[I],Time));
        return 0.f;
    }
    float Beat(float A,float B,float C,float D) const
    {
        return FMath::SmoothStep(A,B,T)*(1.f-FMath::SmoothStep(C,D,T));
    }

    virtual void PreUpdate(UAnimInstance* Instance,float Dt) override
    {
        FAnimSingleNodeInstanceProxy::PreUpdate(Instance,Dt);
        if (auto* Guest=Cast<AAfternoonVisitor>(Instance->GetOwningActor()))
        {
            Look=Guest->Look;
            Tilt=Guest->Tilt;Nod=Guest->Nod;T=Guest->WaveTime;
            Phase=Guest->BreathTime;
            bReveal=Guest->IsInTide();
            Support.bBound=Guest->GetCarrySample().GetSupportFrame(Support.FlapInPelvis);
            Support.TideFrame=Guest->GetTidePoseFrame();
        }
    }
    virtual bool Evaluate(FPoseContext& Output) override
    {
        FAnimSingleNodeInstanceProxy::Evaluate(Output);
        if (bReveal)
        {
            if (Support.TideFrame>=0 && Support.TideFrame<12 &&
                EverydaySkeleton==Output.Pose.GetBoneContainer().GetSerialNumber() &&
                LastEveryday.Num()==Output.Pose.GetNumBones())
            {
                const float W=FMath::SmoothStep(0.f,12.f,float(Support.TideFrame));
                for (FCompactPoseBoneIndex I:Output.Pose.ForEachBoneIndex())
                {
                    const FTransform Target=Output.Pose[I];
                    Output.Pose[I].Blend(LastEveryday[I.GetInt()],Target,W);
                }
            }
            Support.Apply(Output.Pose,Phase,T);
            return true;
        }
        const FBoneContainer& Bones=Output.Pose.GetBoneContainer();
        auto Find=[&Bones](FName Name)
        {
            int32 Index=Bones.GetPoseBoneIndexForBoneName(Name);
            return Index==INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index));
        };
        FCSPose<FCompactPose> Pose;
        Pose.InitPose(Output.Pose);
        auto Rotate=[&](FCompactPoseBoneIndex Bone,FQuat Delta)
        {
            if (Bone==INDEX_NONE) return;
            FTransform Tr=Pose.GetComponentSpaceTransform(Bone);
            Tr.SetRotation((Delta*Tr.GetRotation()).GetNormalized());
            TArray<FBoneTransform,TInlineAllocator<1>> Changes;
            Changes.Emplace(Bone,Tr);
            Pose.LocalBlendCSBoneTransforms(Changes,1.f);
        };
        const float Ready=Beat(.0f,.17f,.20f,.51f);
        const float Chest=Beat(.06f,.63f,1.85f,2.71f);
        const float Elbow=Beat(.135f,.645f,1.94f,2.63f);
        const float Forearm=Beat(.104f,.418f,2.405f,2.89f);
        const float Lift=Beat(.303f,.727f,1.96f,2.51f);
        const float Greeting=Beat(.283f,.767f,2.045f,2.77f);
        const float Bow=Beat(.035f,.365f,.39f,.864f);
        const float Settle=Beat(2.02f,2.46f,2.54f,3.24f);
        const float Breath=FMath::Sin(Phase*2.f*PI/4.8f);
        const float Shift=FMath::Sin(Phase*2.f*PI/7.5f+.34f);
        const float Lead=Wave(T+.127f), Arc=Wave(T+.062f), WristBeat=Wave(T-.034f);
        auto Angles=[](double Yaw,double Pitch,double Side)
        {
            return FQuat(FVector::UpVector,FMath::DegreesToRadians(Yaw))*
                   FQuat(FVector::ForwardVector,FMath::DegreesToRadians(Pitch))*
                   FQuat(FVector::RightVector,FMath::DegreesToRadians(Side));
        };
        // Preserve the source clip below the waist. Let the torso take the
        // weight shift first, then recover against the neck and the loaded hip.
        const double Turn=4.25*Chest+.72*Shift-1.5*Settle+1.35*Lead*Chest;
        const double Lean=2.55*Chest-.95*Ready-1.45*Settle+.55*Shift;
        const double Bend=-3.32*Bow+.94*Chest-.92*Settle+.48*Breath;
        Rotate(Find(TEXT("spine_02")),Angles(.41*Turn,.39*Bend,.46*Lean));
        Rotate(Find(TEXT("spine_04")),Angles(.59*Turn+.18*Look.X,.61*Bend-.16*Nod,.54*Lean));
        Rotate(Find(TEXT("clavicle_r")),Angles(-3.8*Chest-.85*Lead,0.,4.4*Chest-1.5*Ready));
        Rotate(Find(TEXT("clavicle_l")),Angles(.63*Shift-.86*Chest,0.,-.81*Chest+.51*Settle));
        const FQuat HeadTurn=Angles(.82*Look.X-.73*Turn,Look.Y-.84*Nod-5.01*Bow+.66*Chest-.32*Breath,
                                    Tilt-.74*Lean-2.52*Beat(.38f,1.01f,1.61f,2.40f)+.55*Shift);
        Rotate(Find(TEXT("neck_01")),FQuat::Slerp(FQuat::Identity,HeadTurn,.43));
        Rotate(Find(TEXT("head")),FQuat::Slerp(FQuat::Identity,HeadTurn,.57));
        {
            // Only the greeting arm uses free-space pointing.
            auto Point=[&](FName Parent,FName Child,FVector Desired,float Amount)
            {
                if (Amount<=0.f) return;
                const auto A=Find(Parent),B=Find(Child);
                if (A==INDEX_NONE || B==INDEX_NONE) return;
                const FVector Direction=(Pose.GetComponentSpaceTransform(B).GetLocation()-
                    Pose.GetComponentSpaceTransform(A).GetLocation()).GetSafeNormal();
                if (!Direction.IsNearlyZero())
                    Rotate(A,FQuat::Slerp(FQuat::Identity,FQuat::FindBetweenNormals(Direction,Desired.GetSafeNormal()),double(Amount)));
            };
            Point(TEXT("upperarm_r"),TEXT("lowerarm_r"),
                  FVector(-.707+.064*Lead,.43+.045*Ready-.060*Lead,-.46-.113*Ready-.064*Arc-.08*Settle),Elbow);
            // The elbow bends through a palm-forward intermediate position. A
            // direct down-to-up shortest arc can throw the hand out sideways.
            Point(TEXT("lowerarm_r"),TEXT("hand_r"),
                  FMath::Lerp(FVector(.086,.671,-.605),FVector(-.047+.192*Arc,.338+.037*Lead,1.-.096*FMath::Abs(Arc)),double(Lift)),Forearm);
            Point(TEXT("hand_r"),TEXT("middle_01_r"),
                  FVector(-.048+.39*WristBeat,.095+.075*Arc+.155*Settle,1.),Greeting);
            if (Greeting>0.f)
            {
                const auto Wrist=Find(TEXT("hand_r")),Knuckle=Find(TEXT("middle_01_r"));
                const auto Index=Find(TEXT("index_01_r")),Pinky=Find(TEXT("pinky_01_r"));
                if (Wrist!=INDEX_NONE && Knuckle!=INDEX_NONE && Index!=INDEX_NONE && Pinky!=INDEX_NONE)
                {
                    auto At=[&Pose](FCompactPoseBoneIndex Id){return Pose.GetComponentSpaceTransform(Id).GetLocation();};
                    const FVector Axis=(At(Knuckle)-At(Wrist)).GetSafeNormal();
                    const FVector Across=FVector::VectorPlaneProject(At(Index)-At(Pinky),Axis).GetSafeNormal();
                    const FVector Desired=FVector::VectorPlaneProject(FVector::ForwardVector,Axis).GetSafeNormal();
                    const double Twist=FMath::Atan2(Axis.Dot(Across.Cross(Desired)),Across.Dot(Desired));
                    Rotate(Wrist,FQuat(Axis,(FMath::Clamp(Twist,-.91,.91)+.105*Arc)*Greeting));
                    // Uncurl each finger separately. Avoid replacing the existing thumb opposition.
                    static const FName Proximal[]={TEXT("index_01_r"),TEXT("middle_01_r"),TEXT("ring_01_r"),TEXT("pinky_01_r")};
                    static const FName Middle[]={TEXT("index_02_r"),TEXT("middle_02_r"),TEXT("ring_02_r"),TEXT("pinky_02_r")};
                    static const FName Tip[]={TEXT("index_03_r"),TEXT("middle_03_r"),TEXT("ring_03_r"),TEXT("pinky_03_r")};
                    for (int32 I=0;I<4;++I)
                    {
                        const float Delay=.027f*I;
                        const float Open=Beat(.36f+Delay,.704f+Delay,1.925f+Delay,2.61f+Delay);
                        const FVector Fan=Axis+FVector((1.32-I)*.102,.025+.03*I,.0);
                        Point(Proximal[I],Middle[I],Fan,Open*.76f);
                        Point(Middle[I],Tip[I],Fan+FVector(0,.124,0),Open*.71f);
                    }
                }
            }
        }
        FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Pose,Output.Pose);
        Support.Apply(Output.Pose,Phase,T);
        EverydaySkeleton=Bones.GetSerialNumber();
        LastEveryday.SetNumUninitialized(Output.Pose.GetNumBones());
        for (FCompactPoseBoneIndex I:Output.Pose.ForEachBoneIndex()) LastEveryday[I.GetInt()]=Output.Pose[I];
        return true;
    }
};
}
FAnimInstanceProxy* UAfternoonIdle::CreateAnimInstanceProxy(){return new FAfternoonPose(this);}
