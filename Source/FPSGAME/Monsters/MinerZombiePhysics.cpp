#include "MinerZombie.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
struct FMinerBodySpec
{
    const TCHAR* Bone;
    const TCHAR* EndBone;
    float RadiusCm;
    float MassKg;
    float ExtraLengthCm;
};

struct FMinerJointSpec
{
    float Swing1Deg;      // Anatomical flexion/extension (around +Z hinge axis)
    float Swing2Deg;      // Anatomical lateral bend (around +Y axis)
    float TwistDeg;       // Anatomical axial twist (around +X bone shaft)
    float HingeOffsetDeg; // Shifts Frame2 around +Z so knees/elbows bend strictly ONE way!
};

FMinerJointSpec MinerJointLimits(FName BoneName)
{
    const FString S = BoneName.ToString();
    if (S == TEXT("Spine02"))     return {16.f, 12.f, 10.f,  0.f};
    if (S == TEXT("Spine01"))     return {16.f, 12.f, 10.f,  0.f};
    if (S == TEXT("Spine"))       return {18.f, 14.f, 12.f,  0.f};
    if (S == TEXT("neck"))        return {18.f, 14.f, 14.f,  0.f};
    if (S == TEXT("Head"))        return {24.f, 18.f, 20.f,  0.f};
    if (S.Contains(TEXT("UpLeg")))   return {48.f, 22.f, 16.f, 24.f}; // -24..+72 deg forward hip flexion
    if (S.EndsWith(TEXT("Leg")))     return {54.f,  6.f,  8.f, 52.f}; // -2..+106 deg backward knee flexion ONLY!
    if (S.Contains(TEXT("Foot")))    return {24.f, 12.f, 10.f,  0.f};
    if (S.Contains(TEXT("ForeArm"))) return {56.f,  8.f, 22.f, 54.f}; // -2..+110 deg forward-inward elbow flexion ONLY!
    if (S.EndsWith(TEXT("Arm")))     return {64.f, 46.f, 28.f, 30.f}; // Rests naturally down beside torso (-34..+94 deg) without T-pose float or shoulder dislocation!
    if (S.Contains(TEXT("Hand")))    return {24.f, 14.f, 12.f,  0.f};
    return {20.f, 14.f, 12.f, 0.f};
}

struct FMinerRefCapsule
{
    FVector Center;
    FVector HalfAxis;
    double Radius;
};
} // namespace

bool AMinerZombie::PrepareCombatPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
    if (!InMesh || !InMesh->GetPhysicsAsset()) return false;
    UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
    const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
    UE_LOG(LogTemp, Display, TEXT("MINER_PHYSICS_BEFORE asset=%s bodies=%d constraints=%d per_poly=%d"),
        *Asset->GetPathName(), Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num(), InMesh->GetEnablePerPolyCollision());
    if (!bApply) return true;
    if (Ref.FindBoneIndex(TEXT("MinerZombieRoot")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("Hips")) == INDEX_NONE) return false;

    TArray<FTransform> Frames = Ref.GetRefBonePose();
    for (int32 I = 0; I < Frames.Num(); ++I)
        if (Ref.GetParentIndex(I) >= 0) Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];

    auto BonePos = [&](const TCHAR* Name) -> FVector
    {
        const int32 Idx = Ref.FindBoneIndex(Name);
        return Idx != INDEX_NONE ? Frames[Idx].GetLocation() : FVector::ZeroVector;
    };

    // Derive exact component-space anatomical basis directly from the V3 centered reference skeleton!
    const FVector Upright = (BonePos(TEXT("Spine")) - BonePos(TEXT("Hips"))).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const FVector AcrossL = (BonePos(TEXT("LeftArm")) - BonePos(TEXT("RightArm"))).GetSafeNormal(UE_SMALL_NUMBER, FVector::LeftVector);
    FVector Forward = FVector::ZeroVector;
    if (Ref.FindBoneIndex(TEXT("Head")) != INDEX_NONE && Ref.FindBoneIndex(TEXT("headfront")) != INDEX_NONE)
        Forward = (BonePos(TEXT("headfront")) - BonePos(TEXT("Head"))).GetSafeNormal2D();
    if (Forward.IsNearlyZero())
        Forward = FVector::CrossProduct(Upright, AcrossL).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
    FVector LeftDir = FVector::CrossProduct(Forward, Upright).GetSafeNormal(UE_SMALL_NUMBER, AcrossL);
    if (FVector::DotProduct(LeftDir, AcrossL) < 0.0) LeftDir = -LeftDir;
    const FVector RightDir = -LeftDir;

    Asset->Modify();
    Asset->SkeletalBodySetups.Reset();
    Asset->ConstraintSetup.Reset();
    Asset->CollisionDisableTable.Reset();

    // 1) Tiny no-collision container root body (used by AlignContainerRoot during ragdoll handoff).
    {
        auto* Root = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Root->BoneName = TEXT("MinerZombieRoot");
        Root->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Root->PhysicsType = PhysType_Default;
        Root->bConsiderForBounds = false;
        FKSphereElem Sphere;
        const double RootScale = FMath::Max(0.01, Frames[Ref.FindBoneIndex(TEXT("MinerZombieRoot"))].GetScale3D().GetAbsMax());
        Sphere.Radius = 1.f / RootScale;
        Root->AggGeom.SphereElems.Add(Sphere);
        Root->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Root->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Root->DefaultInstance.SetMassOverride(1.f);
        Root->InvalidatePhysicsData();
        Root->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Root);
    }

    // 2) Author 18 crisp anatomical non-bloated combat & ragdoll bodies from scratch (matches BlindSupplicant standard!).
    static const FMinerBodySpec Specs[] = {
        {TEXT("Hips"),          TEXT("Spine02"),          13.0f, 16.0f,  0.0f},
        {TEXT("Spine02"),       TEXT("Spine01"),          12.5f, 12.0f,  0.0f},
        {TEXT("Spine01"),       TEXT("Spine"),            13.0f, 12.0f,  0.0f},
        {TEXT("Spine"),         TEXT("neck"),             13.5f, 14.0f,  0.0f},
        {TEXT("neck"),          TEXT("Head"),              6.0f,  2.5f,  0.0f},
        {TEXT("Head"),          TEXT("head_end"),         11.5f,  6.0f,  0.0f},
        {TEXT("LeftArm"),       TEXT("LeftForeArm"),       6.0f,  4.0f,  0.0f},
        {TEXT("RightArm"),      TEXT("RightForeArm"),      6.0f,  4.0f,  0.0f},
        {TEXT("LeftForeArm"),   TEXT("LeftHand"),          4.8f,  2.5f,  0.0f},
        {TEXT("RightForeArm"),  TEXT("RightHand"),         4.8f,  2.5f,  0.0f},
        {TEXT("LeftHand"),      TEXT("LeftHandMiddle1"),   4.2f,  1.2f,  3.5f},
        {TEXT("RightHand"),     TEXT("RightHandMiddle1"),  4.2f,  1.2f,  3.5f},
        {TEXT("LeftUpLeg"),     TEXT("LeftLeg"),           8.0f,  9.5f,  0.0f},
        {TEXT("RightUpLeg"),    TEXT("RightLeg"),          8.0f,  9.5f,  0.0f},
        {TEXT("LeftLeg"),       TEXT("LeftFoot"),          6.0f,  5.5f,  0.0f},
        {TEXT("RightLeg"),      TEXT("RightFoot"),         6.0f,  5.5f,  0.0f},
        {TEXT("LeftFoot"),      TEXT("LeftToeBase"),       4.6f,  2.0f,  4.5f},
        {TEXT("RightFoot"),     TEXT("RightToeBase"),      4.6f,  2.0f,  4.5f},
    };

    TArray<FMinerRefCapsule> RefCapsules;
    RefCapsules.Add({BonePos(TEXT("MinerZombieRoot")), FVector::ZeroVector, 1.0});

    for (const FMinerBodySpec& Spec : Specs)
    {
        const int32 BoneIdx = Ref.FindBoneIndex(Spec.Bone);
        if (BoneIdx == INDEX_NONE) continue;
        const FTransform& BoneFrame = Frames[BoneIdx];
        const double BoneScale = FMath::Max(0.01, BoneFrame.GetScale3D().GetAbsMax());
        const FVector Start = BoneFrame.GetLocation();
        const int32 EndIdx = Ref.FindBoneIndex(Spec.EndBone);
        FVector End = EndIdx != INDEX_NONE ? Frames[EndIdx].GetLocation() : (Start + Upright * 12.0);
        FVector Axis = (End - Start).GetSafeNormal(UE_SMALL_NUMBER, Upright);
        if (Spec.ExtraLengthCm > 0.f) End += Axis * Spec.ExtraLengthCm;

        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = Spec.Bone;
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->PhysicsType = PhysType_Default;

        if (FName(Spec.Bone) == TEXT("Head"))
        {
            const FVector HeadCenter = Start + Upright * 9.5;
            FKSphereElem HeadSphere;
            HeadSphere.Center = BoneFrame.InverseTransformPosition(HeadCenter);
            HeadSphere.Radius = Spec.RadiusCm / BoneScale;
            Body->AggGeom.SphereElems.Add(HeadSphere);
            RefCapsules.Add({HeadCenter, FVector::ZeroVector, Spec.RadiusCm});
        }
        else
        {
            const double SegLen = FVector::Distance(Start, End);
            const double CylLen = FMath::Max(0.0, SegLen - 2.0 * Spec.RadiusCm);
            const FVector Center = (Start + End) * 0.5;
            FKSphylElem Cap;
            Cap.Center = BoneFrame.InverseTransformPosition(Center);
            Cap.Rotation = FRotationMatrix::MakeFromZ(BoneFrame.InverseTransformVectorNoScale(Axis)).Rotator();
            Cap.Radius = Spec.RadiusCm / BoneScale;
            Cap.Length = CylLen / BoneScale;
            Body->AggGeom.SphylElems.Add(Cap);
            RefCapsules.Add({Center, Axis * (CylLen * 0.5), Spec.RadiusCm});

            // Chest shoulder bar keeps upper arms outside ribcage without tiny unstable clavicle bodies!
            if (FName(Spec.Bone) == TEXT("Spine") &&
                Ref.FindBoneIndex(TEXT("LeftArm")) != INDEX_NONE &&
                Ref.FindBoneIndex(TEXT("RightArm")) != INDEX_NONE)
            {
                const FVector L = BonePos(TEXT("LeftArm"));
                const FVector R = BonePos(TEXT("RightArm"));
                FKSphylElem Bar;
                Bar.Center = BoneFrame.InverseTransformPosition((L + R) * 0.5);
                Bar.Rotation = FRotationMatrix::MakeFromZ(BoneFrame.InverseTransformVectorNoScale((L - R).GetSafeNormal())).Rotator();
                Bar.Radius = 9.0 / BoneScale;
                Bar.Length = FMath::Max(0.0, FVector::Distance(L, R) - 18.0) / BoneScale;
                Body->AggGeom.SphylElems.Add(Bar);
            }
        }

        FBodyInstance& Inst = Body->DefaultInstance;
        Inst.SetCollisionProfileName(TEXT("Ragdoll"));
        Inst.SetResponseToChannel(ECC_Visibility, ECR_Block);
        Inst.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Inst.LinearDamping = 0.72f;
        Inst.AngularDamping = (FName(Spec.Bone) == TEXT("Hips") || FString(Spec.Bone).StartsWith(TEXT("Spine"))) ? 2.6f : 2.0f;
        Inst.SetMassOverride(Spec.MassKg);
        Inst.bUseCCD = true;
        Inst.SetPositionSolverIterationCount(20);
        Inst.SetVelocitySolverIterationCount(10);
        Inst.SetMaxDepenetrationVelocity(58.f);
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
    }
    Asset->UpdateBodySetupIndexMap();

    // 3) Author anatomically-aligned joint constraints (+X=Twist along shaft, +Y=Flexion plane -> Swing1 bends around +Z!).
    for (int32 I = 1; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        const FName Name = Asset->SkeletalBodySetups[I]->BoneName;
        const int32 Bone = Ref.FindBoneIndex(Name);
        int32 Parent = Ref.GetParentIndex(Bone);
        while (Parent >= 0 && Asset->FindBodyIndex(Ref.GetBoneName(Parent)) == INDEX_NONE)
            Parent = Ref.GetParentIndex(Parent);
        if (Parent < 0) continue;
        const FName ParentName = Ref.GetBoneName(Parent);
        const bool bRootJoint = (ParentName == TEXT("MinerZombieRoot"));

        // Determine true child shaft direction (+X = axial twist axis!)
        FVector Shaft = RefCapsules[I].HalfAxis.GetSafeNormal();
        if (Shaft.IsNearlyZero())
        {
            Shaft = (Frames[Bone].GetLocation() - Frames[Parent].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, Upright);
        }

        // Determine anatomical flexion direction (+Y -> rotating +X toward +Y around +Z is natural flexion!)
        const FString NS = Name.ToString();
        const bool bLeft = NS.StartsWith(TEXT("Left"));
        FVector BendDir = Forward;
        if (NS.EndsWith(TEXT("Leg")) && !NS.Contains(TEXT("UpLeg")))
        {
            // Knees bend strictly BACKWARD (-Forward)!
            BendDir = -Forward;
        }
        else if (NS.Contains(TEXT("ForeArm")))
        {
            // Elbows bend strictly FORWARD + INWARD toward chest!
            BendDir = (Forward * 0.85 + (bLeft ? RightDir : LeftDir) * 0.52).GetSafeNormal();
        }
        else if (NS.EndsWith(TEXT("Arm")))
        {
            // Shoulders naturally drop downward & forward beside torso (prevents stiff T-pose arms on ground!).
            BendDir = (Forward * 0.58 - Upright * 0.81).GetSafeNormal();
        }
        else if (NS.Contains(TEXT("Foot")))
        {
            BendDir = Upright;
        }
        else if (FMath::Abs(FVector::DotProduct(Shaft, Forward)) > 0.92)
        {
            BendDir = Upright;
        }
        BendDir = (BendDir - Shaft * FVector::DotProduct(BendDir, Shaft)).GetSafeNormal(UE_SMALL_NUMBER, Upright);

        const FQuat ChildAnchorQ = FRotationMatrix::MakeFromXY(Shaft, BendDir).ToQuat();
        const FMinerJointSpec Lim = MinerJointLimits(Name);
        // Offset Frame2 around local +Z hinge axis so asymmetric knees/elbows/hips bend ONE way and NEVER hyperextend!
        const FQuat ParentAnchorQ = bRootJoint
            ? ChildAnchorQ
            : (ChildAnchorQ * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Lim.HingeOffsetDeg))).GetNormalized();

        const FTransform ChildAnchor(ChildAnchorQ, Frames[Bone].GetLocation());
        const FTransform ParentAnchor(ParentAnchorQ, Frames[Bone].GetLocation());

        auto* Joint = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
        auto& C = Joint->DefaultInstance;
        C.JointName = Name;
        C.ConstraintBone1 = Name;
        C.ConstraintBone2 = ParentName;
        C.SetRefFrame(EConstraintFrame::Frame1, ChildAnchor.GetRelativeTransform(Frames[Bone]));
        C.SetRefFrame(EConstraintFrame::Frame2, ParentAnchor.GetRelativeTransform(Frames[Parent]));
        C.SetLinearXLimit(LCM_Locked, 0.f);
        C.SetLinearYLimit(LCM_Locked, 0.f);
        C.SetLinearZLimit(LCM_Locked, 0.f);
        C.SetAngularSwing1Limit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.Swing1Deg);
        C.SetAngularSwing2Limit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.Swing2Deg);
        C.SetAngularTwistLimit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.TwistDeg);
        C.SetLinearBreakable(false, 0.f);
        C.SetAngularBreakable(false, 0.f);
        C.SetDisableCollision(true);
        C.SetProjectionParams(true, 0.25f, 0.25f, 2.f, 15.f);
        Asset->ConstraintSetup.Add(Joint);
        Asset->DisableCollision(I, Asset->FindBodyIndex(ParentName));
    }

    // 4) Suppress rest-pose overlaps & tight adjacent pairs so handoff never kicks/explodes joints!
    for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        for (int32 J = I + 1; J < Asset->SkeletalBodySetups.Num(); ++J)
        {
            const FName NA = Asset->SkeletalBodySetups[I]->BoneName;
            const FName NB = Asset->SkeletalBodySetups[J]->BoneName;
            bool bDisable = (NA == TEXT("MinerZombieRoot") || NB == TEXT("MinerZombieRoot"));
            // Always disable thigh<->thigh and grand-parent torso segments to avoid internal wedging
            if ((NA == TEXT("LeftUpLeg") && NB == TEXT("RightUpLeg")) ||
                (NA == TEXT("Hips") && (NB == TEXT("Spine01") || NB == TEXT("Spine"))) ||
                (NA == TEXT("Spine02") && NB == TEXT("Spine")) ||
                (NA == TEXT("Spine01") && (NB == TEXT("neck") || NB == TEXT("LeftArm") || NB == TEXT("RightArm"))) ||
                (NA == TEXT("Spine") && (NB == TEXT("Head") || NB == TEXT("LeftArm") || NB == TEXT("RightArm"))))
            {
                bDisable = true;
            }
            if (!bDisable)
            {
                const FMinerRefCapsule& CA = RefCapsules[I];
                const FMinerRefCapsule& CB = RefCapsules[J];
                FVector NearA, NearB;
                FMath::SegmentDistToSegmentSafe(CA.Center - CA.HalfAxis, CA.Center + CA.HalfAxis,
                    CB.Center - CB.HalfAxis, CB.Center + CB.HalfAxis, NearA, NearB);
                bDisable = FVector::DistSquared(NearA, NearB) < FMath::Square(CA.Radius + CB.Radius + 1.5);
            }
            if (bDisable) Asset->DisableCollision(I, J);
        }
    }

    Asset->UpdateBoundsBodiesArray();
    Asset->MarkPackageDirty();
    UE_LOG(LogTemp, Display, TEXT("MINER_PHYSICS_PREPARED_V4 bodies=%d constraints=%d trace=SimpleAsComplex"),
        Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
    return true;
#else
    return false;
#endif
}
