#include "FPSGunplayAnimInstance.h"
#include "DesertEagleFerroReload.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "TwoBoneIK.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "AnimNodes/AnimNode_TwoWayBlend.h"
#include "Animation/BoneReference.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "CustomBoneIndexArray.h"
#include "Components/SkeletalMeshComponent.h"
#include "PistolDualAimNode.h"
#include "SteelGauntletPoseNode.h"
#include "GripPoseLayer.h"
#include "WeaponGripProfile.h"
#include "WeaponGripProfileNode.h"
#include "WeaponArmIdleHandoffNode.h"
#include "M24BipodBoltStabilizeNode.h"
#include "M24ModStockRightHandNode.h"
#include "Super90SupportArmNode.h"
#include "ASH12EclipseHandFit.h"
#include "ASH12RoseLineHandFit.h"
#include "RifleFireSelectorNode.h"

// Apply cartridge visibility after blending so a partially loaded cylinder
// never gains live rounds from the idle pose. Baked extraction stays intact.
struct FDW715CartridgePose : FAnimNode_Base
{
    FPoseLink Source;
    FBoneReference Cases[6], Rounds[6];
    bool bEnabled = false;
    int32 LiveRounds = 6, Cartridges = 6;
    FDW715CartridgePose()
    {
        for (int32 I = 0; I < 6; ++I)
        {
            Cases[I].BoneName = *FString::Printf(TEXT("WPN_Case_%d"), I);
            Rounds[I].BoneName = *FString::Printf(TEXT("WPN_Round_%d"), I);
        }
    }
    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override { Source.Initialize(Context); }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        const auto& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        for (int32 I = 0; I < 6; ++I)
        {
            if (Bones.GetReferenceSkeleton().FindBoneIndex(Cases[I].BoneName) != INDEX_NONE) Cases[I].Initialize(Bones);
            if (Bones.GetReferenceSkeleton().FindBoneIndex(Rounds[I].BoneName) != INDEX_NONE) Rounds[I].Initialize(Bones);
        }
    }
    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override { Source.Update(Context); }
    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if (!bEnabled) return;
        const auto& Bones = Output.Pose.GetBoneContainer();
        for (int32 I = 0; I < 6; ++I)
        {
            if (I >= Cartridges && Cases[I].IsValidToEvaluate(Bones))
                Output.Pose[Cases[I].GetCompactPoseIndex(Bones)].SetScale3D(FVector::ZeroVector);
            if (I >= LiveRounds && Rounds[I].IsValidToEvaluate(Bones))
                Output.Pose[Rounds[I].GetCompactPoseIndex(Bones)].SetScale3D(FVector::ZeroVector);
        }
    }
};

// 单手副手枪沿用主手枪这张图：求值后把姿态**在组件空间**里绕镜面反射。
// 镜面由 MirrorPlane 给出（角色每帧按"物体空间里的相机右轴"换算），对任意机位/开镜
// 旋转都成立；不能用固定的 EAxis::X——开镜标定后的旋转带俯仰和横滚，X 面不再等于
// 相机竖直面，枪会歪、并被推穿近裁剪面。
// 全骨架统一反射，枪械子树（WPN_root 以下）跟着被镜像的右手走，落点就是左手，
// 握持关系自动保持。组件保持正缩放，贴图/刻字/绕序都不翻面。
struct FLoneLeftHandMirrorNode : FAnimNode_Base
{
    FPoseLink Source;
    bool bEnabled = false;
    // 骨架里有武器根骨才为真；否则角色退回镜像场景节点。
    bool bReady = false;
    // 物体空间的镜面法线（单位向量）。角色每帧写入，指向相机的左/右轴在网格空间的方向。
    FVector MirrorPlane = FVector::RightVector;
    // 每帧复用的组件空间缓存，避免动画线程上重复分配。
    TArray<FTransform> SnapshotSpace, WriteSpace;

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override { Source.Initialize(Context); }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        // 只要骨架里还有 WPN_root 就说明这是可镜像的武器骨架；实际反射不依赖它。
        const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        bReady = Bones.GetReferenceSkeleton().FindBoneIndex(TEXT("WPN_root")) != INDEX_NONE;
    }
    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override { Source.Update(Context); }
    virtual void Evaluate_AnyThread(FPoseContext& Output) override;
};

// 绕任意平面反射组件空间变换。N 是镜面法线（物体空间，单位向量）。
// 位置：P' = P - 2*(P·N)*N；旋转：M·R·M，M 为反射矩阵（此处用四元数等价式）。
static FORCEINLINE FVector MirrorPointAboutPlane(const FVector& P, const FVector& N)
{
    return P - 2.f * FVector::DotProduct(P, N) * N;
}

// 反射只翻法线方向上的分量；旋转的镜像是 R' = M·R·M。R 的轴是特征值 1 的方向，
// 故 M·R·M 的轴就是 M·a、角度取反，得到下面的轴角等价式。
static FORCEINLINE FQuat MirrorQuatAboutPlane(const FQuat& Q, const FVector& N)
{
    FVector Axis; float Angle;
    Q.ToAxisAndAngle(Axis, Angle);
    const FVector MirroredAxis = MirrorPointAboutPlane(Axis, N).GetSafeNormal();
    // 单位旋转或退化轴：保持原样，避免用零轴构造非归一化四元数。
    if (MirroredAxis.IsNearlyZero() || FMath::IsNearlyZero(Angle))
        return FQuat(Q).GetNormalized();
    return FQuat(MirroredAxis, -Angle);
}

void FLoneLeftHandMirrorNode::Evaluate_AnyThread(FPoseContext& Output)
{
    Source.Evaluate(Output);
    if (!bEnabled || !bReady) return;
    FCompactPose& Pose = Output.Pose;
    const FBoneContainer& Bones = Pose.GetBoneContainer();
    const int32 Num = Pose.GetNumBones();
    if (Num <= 0) return;

    const FVector N = MirrorPlane.GetSafeNormal();
    if (N.IsNearlyZero()) return;

    // 全骨架统一反射：每根骨的组件空间变换都换成镜面另一侧，握持关系自动保持
    // （枪跟着被镜像的右手走，落点就是左手）。不需要再把枪械子树单独重摆。
    SnapshotSpace.SetNumUninitialized(Num);
    for (int32 I = 0; I < Num; ++I)
    {
        const FCompactPoseBoneIndex Index(I);
        const FCompactPoseBoneIndex Parent = Bones.GetParentBoneIndex(Index);
        SnapshotSpace[I] = Parent.IsValid() ? Pose[Index] * SnapshotSpace[Parent.GetInt()] : Pose[Index];
    }

    // 先在组件空间反射，再换算回局部空间写回。
    WriteSpace.SetNumUninitialized(Num);
    for (int32 I = 0; I < Num; ++I)
    {
        const FCompactPoseBoneIndex Index(I);
        const FCompactPoseBoneIndex Parent = Bones.GetParentBoneIndex(Index);
        const FTransform Mirrored(MirrorQuatAboutPlane(SnapshotSpace[I].GetRotation(), N),
            MirrorPointAboutPlane(SnapshotSpace[I].GetTranslation(), N),
            SnapshotSpace[I].GetScale3D());
        WriteSpace[I] = Mirrored;
        Pose[Index] = Parent.IsValid() ? Mirrored * WriteSpace[Parent.GetInt()].Inverse() : Mirrored;
    }
}

// MW19 rifles drive WPN_root under VM_Root while hand_r sits at the end of the arm chain.
// Blending locals independently separates the rifle from the palm and twists the forearm.
// When enabled for MW19 rifles, interpolate WPN_root in hand_r grip-space, solve planted
// support-hand TwoBoneIK, and redistribute forearm twist across lowerarm_twist_01/02.
struct FMW19GripSpaceBlend final : FAnimNode_TwoWayBlend
{
    FBoneReference Gun, Right, Left;
    FBoneReference LeftTwist1, LeftTwist2;
    bool bUseGripSpace = false;
    FMW19GripSpaceBlend()
    {
        Gun.BoneName = TEXT("WPN_root");
        Right.BoneName = TEXT("hand_r");
        Left.BoneName = TEXT("hand_l");
        LeftTwist1.BoneName = TEXT("lowerarm_twist_01_l");
        LeftTwist2.BoneName = TEXT("lowerarm_twist_02_l");
    }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        FAnimNode_TwoWayBlend::CacheBones_AnyThread(Context);
        const auto& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        for (auto* Bone : {&Gun, &Right, &Left, &LeftTwist1, &LeftTwist2})
            if (Bones.GetReferenceSkeleton().FindBoneIndex(Bone->BoneName) != INDEX_NONE)
                Bone->Initialize(Bones);
    }
    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        const auto& Bones = Output.Pose.GetBoneContainer();
        if (!bUseGripSpace || !bAIsRelevant || !bBIsRelevant ||
            !Gun.IsValidToEvaluate(Bones) || !Right.IsValidToEvaluate(Bones))
        {
            FAnimNode_TwoWayBlend::Evaluate_AnyThread(Output);
            return;
        }
        const auto G = Gun.GetCompactPoseIndex(Bones);
        const auto H = Right.GetCompactPoseIndex(Bones);
        const auto Component = [&Bones](const FCompactPose& Pose, FCompactPoseBoneIndex Index)
        {
            FTransform Result = FTransform::Identity;
            for (; Index.IsValid(); Index = Bones.GetParentBoneIndex(Index))
                Result = Result * Pose[Index];
            return Result;
        };
        FPoseContext To(Output);
        A.Evaluate(Output);
        B.Evaluate(To);
        const auto Grip = [&](const FCompactPose& Pose)
        {
            return Component(Pose, G).GetRelativeTransform(Component(Pose, H));
        };
        FTransform Relative;
        Relative.Blend(Grip(Output.Pose), Grip(To.Pose), InternalBlendAlpha);
        FTransform SupportFrame = FTransform::Identity;
        bool bPlanted = false;
        if (Left.IsValidToEvaluate(Bones))
        {
            const auto Wrist = Left.GetCompactPoseIndex(Bones);
            const auto InGrip = [&](const FCompactPose& Pose)
            {
                return Component(Pose, Wrist).GetRelativeTransform(Component(Pose, G));
            };
            const auto FromGrip = InGrip(Output.Pose), ToGrip = InGrip(To.Pose);
            bPlanted = (FromGrip.GetLocation() - ToGrip.GetLocation()).Size() *
                Component(Output.Pose, G).GetScale3D().GetAbsMax() < 0.38 &&
                FromGrip.GetRotation().AngularDistance(ToGrip.GetRotation()) < 0.06;
            if (bPlanted) SupportFrame.Blend(FromGrip, ToGrip, InternalBlendAlpha);
        }
        FAnimationPoseData Result(Output);
        const FAnimationPoseData Target(To);
        FAnimationRuntime::BlendTwoPosesTogetherInPlace(Result, Target, 1.f - InternalBlendAlpha);
        const auto Mounted = Relative * Component(Output.Pose, H);
        const auto Local = Mounted.GetRelativeTransform(Component(Output.Pose, Bones.GetParentBoneIndex(G)));
        Output.Pose[G].SetTranslation(Local.GetTranslation());
        Output.Pose[G].SetRotation(Local.GetRotation().GetNormalized());
        if (!bPlanted) return;
        const auto Wrist = Left.GetCompactPoseIndex(Bones);
        const auto Elbow = Bones.GetParentBoneIndex(Wrist);
        if (!Elbow.IsValid()) return;
        const auto Shoulder = Bones.GetParentBoneIndex(Elbow);
        if (!Shoulder.IsValid()) return;
        const FQuat PrevWristLocalRot = Output.Pose[Wrist].GetRotation().GetNormalized();
        const auto TargetHand = SupportFrame * Mounted;
        auto Upper = Component(Output.Pose, Shoulder);
        auto Forearm = Component(Output.Pose, Elbow);
        auto Hand = Component(Output.Pose, Wrist);
        const double L1 = FVector::Distance(Upper.GetLocation(), Forearm.GetLocation());
        const double L2 = FVector::Distance(Forearm.GetLocation(), Hand.GetLocation());
        if (L1 < 1. || L2 < 1.) return;
        // The two endpoints agree on a planted palm, but interpolating the
        // weapon and shoulder independently can put the grip outside the
        // reachable annulus during draw / sprint interruptions. Move the
        // isolated support clavicle, preserving both arm lengths and pole.
        const FVector Reach=TargetHand.GetLocation()-Upper.GetLocation();
        const double D=Reach.Size();
        const double MaxReach=L1+L2,MinReach=FMath::Abs(L1-L2);
        constexpr double BendMargin=.35; // cm, smooth onset before a straight elbow
        if(D>MaxReach-2.*BendMargin||D<MinReach+2.*BendMargin)
        {
            const auto Collar=Bones.GetParentBoneIndex(Shoulder);
            bool Independent=Collar.IsValid();
            for(auto Tip:{H,G})
                for(auto I=Tip;I.IsValid();I=Bones.GetParentBoneIndex(I))
                    if(I==Collar){Independent=false;break;}
            if(Independent)
            {
                const auto Ease=[](double Excess)
                {
                    if(Excess<=-2.*BendMargin)return 0.;
                    if(Excess>=0.)return Excess+BendMargin;
                    return FMath::Square(Excess+2.*BendMargin)/(4.*BendMargin);
                };
                const auto Axis=Reach.GetSafeNormal(UE_SMALL_NUMBER,(Hand.GetLocation()-Upper.GetLocation()).GetSafeNormal());
                const FVector Shift=Axis*(Ease(D-MaxReach)-Ease(MinReach-D));
                FTransform Parent=Component(Output.Pose,Collar);
                Parent.AddToTranslation(Shift);
                Output.Pose[Collar].SetTranslation(Parent.GetRelativeTransform(
                    Component(Output.Pose,Bones.GetParentBoneIndex(Collar))).GetTranslation());
                Upper.AddToTranslation(Shift);Forearm.AddToTranslation(Shift);Hand.AddToTranslation(Shift);
            }
        }
        const FVector Pole = Forearm.GetLocation();
        AnimationCore::SolveTwoBoneIK(Upper, Forearm, Hand, Pole, TargetHand.GetLocation(), L1, L2, false, 1., 1.);
        Hand.SetRotation(TargetHand.GetRotation());
        Output.Pose[Shoulder] = Upper.GetRelativeTransform(Component(Output.Pose, Bones.GetParentBoneIndex(Shoulder)));
        Output.Pose[Elbow] = Forearm.GetRelativeTransform(Upper);
        Output.Pose[Wrist] = Hand.GetRelativeTransform(Forearm);
        for (auto Index : {Shoulder, Elbow, Wrist}) Output.Pose[Index].NormalizeRotation();
        const FVector AxisL = Output.Pose[Wrist].GetTranslation().GetSafeNormal();
        if (!AxisL.IsNearlyZero())
        {
            const FQuat DeltaWrist = (Output.Pose[Wrist].GetRotation() * PrevWristLocalRot.Inverse()).GetNormalized();
            const double DeltaTwist = FMath::UnwindRadians(2.0 * FMath::Atan2(
                static_cast<double>(FVector(DeltaWrist.X, DeltaWrist.Y, DeltaWrist.Z) | AxisL),
                static_cast<double>(DeltaWrist.W)));
            if (FMath::Abs(DeltaTwist) > 1e-4)
            {
                if (LeftTwist2.IsValidToEvaluate(Bones))
                {
                    const auto T2 = LeftTwist2.GetCompactPoseIndex(Bones);
                    if (Bones.GetParentBoneIndex(T2) == Elbow)
                        Output.Pose[T2].SetRotation((FQuat(AxisL, DeltaTwist * (1.0 / 3.0)) * Output.Pose[T2].GetRotation()).GetNormalized());
                }
                if (LeftTwist1.IsValidToEvaluate(Bones))
                {
                    const auto T1 = LeftTwist1.GetCompactPoseIndex(Bones);
                    if (Bones.GetParentBoneIndex(T1) == Elbow)
                        Output.Pose[T1].SetRotation((FQuat(AxisL, DeltaTwist * (2.0 / 3.0)) * Output.Pose[T1].GetRotation()).GetNormalized());
                }
            }
        }
    }
};

struct FFPSGunplayAnimProxy : FAnimInstanceProxy
{
    FAnimNode_SequenceEvaluator_Standalone Idle;
    FAnimNode_SequenceEvaluator_Standalone Aim;
    FAnimNode_SequenceEvaluator_Standalone AdsTrans;
    FAnimNode_SequenceEvaluator_Standalone Action, EmptySlap;
    FAnimNode_TwoWayBlend EmptyContact;
    FAnimNode_SequenceEvaluator_Standalone Sprint;
    FAnimNode_SequenceEvaluator_Standalone SprintLoop;
    FMW19GripSpaceBlend SprintMotionBlend;
    FMW19GripSpaceBlend SprintBlend;
    FMW19GripSpaceBlend AimBlend;
    FMW19GripSpaceBlend AdsTransBlend;
    FMW19GripSpaceBlend ActionBlend;
    TWeakObjectPtr<UAnimSequence> CachedMW19Idle;
    TWeakObjectPtr<UAnimSequence> CachedAimClip;
    bool bMW19Rifle = false;
    bool bLoopAimClip = false;
    FM24BipodBoltStabilizeNode M24BipodBoltStabilize;
    FWeaponArmIdleHandoffNode ArmIdleHandoff;
    FDW715CartridgePose CartridgePose;
    FFerroMagazinePose FerroMagazine;
    FAnimNode_SequenceEvaluator_Standalone DualAimReference;
    FWeaponGripProfileNode DualAimReferenceProfile;
    FPistolDualAimNode DualAim;
    FSteelGauntletPoseNode SteelGauntletPose;
    FRifleFireSelectorNode RifleFireSelector;
    FSuper90SupportArmNode Super90SupportArm;
    FEclipseHandFitNode EclipseHands;
    FRoseLineHandFitNode RoseLineHands;
    FM24ModStockRightHandNode M24ModStockRightHand;
    FLoneLeftHandMirrorNode LoneLeftHandMirror;
    // GripLayer56: one layer per channel, before the channels are blended.
    FGripPoseLayerNode IdleGrip, SprintGrip, AimGrip, AdsTransGrip, ActionGrip;
    FWeaponGripProfileNode IdleProfile, AimProfile, ActionProfile, SprintProfile, SprintLoopProfile;

    explicit FFPSGunplayAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance)
    {
        IdleGrip.Source.SetLinkNode(&Idle);
        IdleProfile.Source.SetLinkNode(&IdleGrip);
        SprintBlend.A.SetLinkNode(&IdleProfile);
        SprintProfile.Source.SetLinkNode(&Sprint);
        SprintLoopProfile.Source.SetLinkNode(&SprintLoop);
        SprintMotionBlend.A.SetLinkNode(&SprintProfile);
        SprintMotionBlend.B.SetLinkNode(&SprintLoopProfile);
        SprintGrip.Source.SetLinkNode(&SprintMotionBlend);
        SprintBlend.B.SetLinkNode(&SprintGrip);
        AimBlend.A.SetLinkNode(&SprintBlend);
        AimGrip.Source.SetLinkNode(&Aim);
        AimProfile.Source.SetLinkNode(&AimGrip);
        AimBlend.B.SetLinkNode(&AimProfile);
        AdsTransGrip.Source.SetLinkNode(&AdsTrans);
        AdsTransBlend.A.SetLinkNode(&AimBlend);
        AdsTransBlend.B.SetLinkNode(&AdsTransGrip);
        ActionBlend.A.SetLinkNode(&AdsTransBlend);
        EmptyContact.A.SetLinkNode(&Action);
        EmptyContact.B.SetLinkNode(&EmptySlap);
        ActionGrip.Source.SetLinkNode(&EmptyContact);
        ActionProfile.Source.SetLinkNode(&ActionGrip);
        M24BipodBoltStabilize.Source.SetLinkNode(&ActionProfile);
        M24BipodBoltStabilize.Reference.SetLinkNode(&AimBlend);
        ActionBlend.B.SetLinkNode(&M24BipodBoltStabilize);
        ArmIdleHandoff.Source.SetLinkNode(&ActionBlend);
        ArmIdleHandoff.Reference.SetLinkNode(&IdleProfile);
        CartridgePose.Source.SetLinkNode(&ArmIdleHandoff);
        FerroMagazine.Source.SetLinkNode(&CartridgePose);
        DualAim.Source.SetLinkNode(&FerroMagazine);
        DualAimReferenceProfile.Source.SetLinkNode(&DualAimReference);
        DualAim.Reference.SetLinkNode(&DualAimReferenceProfile);
        SteelGauntletPose.Source.SetLinkNode(&DualAim);
        RifleFireSelector.Source.SetLinkNode(&SteelGauntletPose);
        Super90SupportArm.Source.SetLinkNode(&RifleFireSelector);
        EclipseHands.Source.SetLinkNode(&Super90SupportArm);
        RoseLineHands.Source.SetLinkNode(&EclipseHands);
        M24ModStockRightHand.Source.SetLinkNode(&RoseLineHands);
        LoneLeftHandMirror.Source.SetLinkNode(&M24ModStockRightHand);
    }

    virtual FAnimNode_Base* GetCustomRootNode() override { return &LoneLeftHandMirror; }
    virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override
    {
        Nodes.Append({&Idle, &Sprint, &SprintLoop, &SprintMotionBlend, &SprintBlend, &Aim, &AdsTrans, &AdsTransGrip, &AdsTransBlend, &Action, &EmptySlap, &EmptyContact, &AimBlend, &ActionBlend, &M24BipodBoltStabilize, &CartridgePose, &FerroMagazine, &DualAimReference, &DualAimReferenceProfile, &DualAim, &SteelGauntletPose, &RifleFireSelector, &Super90SupportArm, &LoneLeftHandMirror,
            &EclipseHands, &RoseLineHands, &M24ModStockRightHand, &ArmIdleHandoff, &IdleGrip, &SprintGrip, &AimGrip, &ActionGrip,
            &IdleProfile, &AimProfile, &ActionProfile, &SprintProfile, &SprintLoopProfile});
    }
    virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
        UFPSGunplayAnimInstance* Data = CastChecked<UFPSGunplayAnimInstance>(Instance);
        if (CachedMW19Idle.Get() != Data->IdleClip.Get())
        {
            CachedMW19Idle = Data->IdleClip.Get();
            const FString IdlePath = Data->IdleClip ? Data->IdleClip->GetPathName() : FString();
            bMW19Rifle = IdlePath.StartsWith(TEXT("/Game/Weapons/M4A1_MW19_R8/"))
                || IdlePath.StartsWith(TEXT("/Game/Weapons/AKM_MW19_R1/"));
        }
        for (auto* Layer : {&SprintMotionBlend, &SprintBlend, &AimBlend, &AdsTransBlend, &ActionBlend})
            Layer->bUseGripSpace = bMW19Rifle;
        LoneLeftHandMirror.bEnabled = Data->bMirrorLeftHand;
        // 镜面法线由角色按"相机右轴在网格物体空间的方向"每帧给出，跟着开镜标定旋转走。
        LoneLeftHandMirror.MirrorPlane = Data->LeftHandMirrorPlane;
        // 骨架能否镜像在骨骼缓存时就确定了，实时回告角色（否则退回镜像场景节点）。
        Data->bLeftHandMirrorReady = LoneLeftHandMirror.bReady;
        RifleFireSelector.Weight = Data->FireSelectorThumbWeight;
        for (int32 I = 0; I < 3; ++I) RifleFireSelector.ThumbDelta[I] = Data->FireSelectorThumbDelta[I];
        DualAim.bEnabled=Data->bDualPistolAim;
        DualAim.Side=FMath::Clamp(Data->DualPistolSide,0,1);
        DualAim.Weight=Data->DualPistolAimAlpha;
        DualAim.ADSWeight=Data->LonePistolADSAlpha;
        DualAim.EyeDistance=Data->LonePistolEyeDistance;
        DualAim.OpticMount=Data->LonePistolOpticMount;
        DualAim.SightRear=Data->LonePistolSightRear;
        DualAim.SightFront=Data->LonePistolSightFront;
        DualAim.SightUp=Data->LonePistolSightUp;
        if(DualAim.OpticBone.BoneName!=Data->LonePistolSightBone)
        {
            DualAim.OpticBone.BoneName=Data->LonePistolSightBone;
            if(!DualAim.OpticBone.BoneName.IsNone())DualAim.OpticBone.Initialize(GetRequiredBones());
        }
        if(DualAim.bEnabled)DualAim.Target=GetSkelMeshComponent()->GetComponentTransform().InverseTransformPosition(Data->DualPistolAimTargetWorld);
        DualAimReference.SetSequence(Data->IdleClip);
        DualAimReference.SetExplicitTime(0.f);
        CartridgePose.bEnabled = Data->bRevolver;
        FerroMagazine.Configure(GetSkelMeshComponent(),Data->ActionClip.Get(),Data->ActionTime,Data->ActionAlpha);
        CartridgePose.LiveRounds = Data->RevolverLiveRounds;
        CartridgePose.Cartridges = Data->RevolverCartridges;
        Idle.SetSequence(Data->IdleClip);
        Aim.SetSequence(Data->AimClip ? Data->AimClip : Data->IdleClip);
        Action.SetSequence(Data->ActionClip ? Data->ActionClip : Data->IdleClip);
        Sprint.SetSequence(Data->SprintClip ? Data->SprintClip : Data->IdleClip);
        Sprint.SetExplicitTime(Data->SprintTime);
        SprintLoop.SetSequence(Data->SprintLoopClip ? Data->SprintLoopClip : Data->IdleClip);
        SprintLoop.SetExplicitTime(Data->SprintLoopTime);
        SprintMotionBlend.Alpha = Data->SprintLoopClip ? Data->SprintLoopAlpha : 0.f;
        // Locomotion precedes ADS and action blending: reload/fire own their contacts.
        SprintBlend.Alpha = Data->SprintClip ? Data->SprintAlpha : 0.f;
        const auto LoopTime = [](UAnimSequence* Clip, float Time)
        {
            return Clip && Clip->GetPlayLength() > SMALL_NUMBER ? FMath::Fmod(Time, Clip->GetPlayLength()) : 0.0f;
        };
        const float IdleTime = LoopTime(Data->IdleClip, Data->BaseTime);
        if (CachedAimClip.Get() != Data->AimClip.Get())
        {
            CachedAimClip = Data->AimClip.Get();
            bLoopAimClip = Data->AimClip && (Data->AimClip->GetPathName().StartsWith(TEXT("/Game/Weapons/M4A1_MW19_R8/"))
                || Data->AimClip->GetPathName().StartsWith(TEXT("/Game/Weapons/AKM_MW19_R1/")));
        }
        const float AimTime = (Data->AimClip == Data->IdleClip || bLoopAimClip) ? LoopTime(Data->AimClip, Data->BaseTime) : 0.f;
        Idle.SetExplicitTime(IdleTime);
        DualAimReference.SetExplicitTime(LoopTime(Data->IdleClip, Data->BaseTime));
        // Shared-grip ADS must sample the same frame on both sides of the blend.
        Aim.SetExplicitTime(AimTime);
        AdsTrans.SetSequence(Data->AdsTransClip ? Data->AdsTransClip : Data->IdleClip);
        AdsTrans.SetExplicitTime(Data->AdsTransTime);
        AdsTransBlend.Alpha = Data->AdsTransClip ? FMath::Clamp(Data->AdsTransAlpha, 0.f, 1.f) : 0.f;
        Action.SetExplicitTime(Data->ActionTime);
        EmptyContact.Alpha=Data->EmptySlapClip && Data->ActionClip ? Data->EmptySlapWeight : 0.f;
        EmptySlap.SetSequence(Data->EmptySlapClip.Get());
        if (EmptyContact.Alpha>0.f) EmptySlap.SetExplicitTime(Data->EmptySlapTime);
        ActionGrip.ClipSeconds=Data->ActionTime;
        AimBlend.Alpha = Data->AimAlpha;
        ActionBlend.Alpha = Data->ActionClip ? Data->ActionAlpha : 0.0f;
        M24BipodBoltStabilize.Alpha = Data->ActionClip ? Data->M24BipodBoltStabilizeAlpha : 0.0f;
        M24BipodBoltStabilize.SourceTime = Data->M24BipodBoltTime;
        M24BipodBoltStabilize.Mode = static_cast<EBipodStabilizeMode>(Data->BipodStabilizeMode);
        M24BipodBoltStabilize.BipodHingeForwardCM = Data->BipodHingeForwardCM;
        ArmIdleHandoff.Alpha=Data->ArmIdleHandoffAlpha;
        const auto Grip = [](FGripPoseLayerNode& Node, bool bEnabled, UAnimSequence* Base, UAnimSequence* Family, UAnimSequence* Clip)
        {
            Node.bEnabled = bEnabled && Base && Family;
            Node.BaseRef = Base; Node.FamilyRef = Family; Node.Clip = Clip;
        };
        Grip(IdleGrip, Data->bGripIdle, Data->GripIdleBase, Data->GripIdleFamily, Data->IdleClip);
        IdleGrip.ApproachMode = bMW19Rifle ? EGripApproachMode::MW19Action : EGripApproachMode::Legacy;
        Grip(SprintGrip, Data->bGripSprint && Data->SprintClip, Data->GripIdleBase, Data->GripIdleFamily, Data->SprintClip);
        SprintGrip.bContinuousClips = bMW19Rifle;
        SprintGrip.ApproachMode = bMW19Rifle ? EGripApproachMode::MW19Sprint : EGripApproachMode::Legacy;
        Grip(AimGrip, Data->bGripAim, Data->GripAimBase, Data->GripAimFamily, Data->AimClip);
        AimGrip.ApproachMode = bMW19Rifle ? EGripApproachMode::MW19Action : EGripApproachMode::Legacy;
        Grip(AdsTransGrip, Data->bGripIdle && Data->AdsTransClip && Data->AdsTransAlpha > UE_SMALL_NUMBER,
            Data->GripIdleBase, Data->GripIdleFamily, Data->AdsTransClip);
        AdsTransGrip.bContinuousClips = bMW19Rifle;
        AdsTransGrip.ApproachMode = bMW19Rifle ? EGripApproachMode::MW19Action : EGripApproachMode::Legacy;
        Grip(ActionGrip, Data->bGripAction, Data->bGripActionAim ? Data->GripAimBase : Data->GripIdleBase,
            Data->bGripActionAim ? Data->GripAimFamily : Data->GripIdleFamily, Data->ActionClip);
        ActionGrip.bContinuousClips = bMW19Rifle;
        ActionGrip.ApproachMode = bMW19Rifle ? EGripApproachMode::MW19Action : EGripApproachMode::Legacy;
        const auto Profile=[Data](FWeaponGripProfileNode& Node,UAnimSequence* Clip,float Time)
        {
            Node.Profile=Data->GripProfile;Node.Clip=Clip;Node.Time=Time;
        };
        Profile(IdleProfile,Data->IdleClip,LoopTime(Data->IdleClip,Data->BaseTime));
        // Match the visible idle, including sparse native-grip corrections.
        Profile(DualAimReferenceProfile,Data->IdleClip,IdleTime);
        if(Data->LonePistolADSAlpha<=SMALL_NUMBER)DualAimReferenceProfile.Profile=nullptr;
        Profile(AimProfile,Data->AimClip?Data->AimClip:Data->IdleClip,AimTime);
        Profile(ActionProfile,Data->ActionClip?Data->ActionClip:Data->IdleClip,Data->ActionTime);
        if(Data->ActionGripProfile)ActionProfile.Profile=Data->ActionGripProfile;
        Profile(SprintProfile,Data->SprintClip?Data->SprintClip:Data->IdleClip,Data->SprintTime);
        Profile(SprintLoopProfile,Data->SprintLoopClip?Data->SprintLoopClip:Data->IdleClip,Data->SprintLoopTime);
        M24ModStockRightHand.bEnabled = Data->bM24ModularStock;
        SteelGauntletPose.Configure(*Data);
        Super90SupportArm.Configure(*GetSkelMeshComponent());
        EclipseHands.Configure(*GetSkelMeshComponent());
        RoseLineHands.Configure(*GetSkelMeshComponent(),Data->ActionClip.Get(),Data->ActionTime,Data->ActionAlpha);
    }
};

FAnimInstanceProxy* UFPSGunplayAnimInstance::CreateAnimInstanceProxy() { return new FFPSGunplayAnimProxy(this); }
void UFPSGunplayAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }
void UFPSGunplayAnimInstance::ConfigurePreviewPose(UAnimSequence* InIdle, UAnimSequence* InAction, float InActionTime, float InActionAlpha, bool bInM24ModularStock)
{
    IdleClip = InIdle;
    ActionClip = InAction;
    ActionTime = InActionTime;
    ActionAlpha = InActionAlpha;
    bM24ModularStock = bInM24ModularStock;
    if (USkeletalMeshComponent* Sk = GetSkelMeshComponent())
    {
        Sk->TickAnimation(0.016f, false);
        Sk->RefreshBoneTransforms();
        Sk->FinalizeBoneTransform();
        Sk->UpdateChildTransforms();
    }
}
