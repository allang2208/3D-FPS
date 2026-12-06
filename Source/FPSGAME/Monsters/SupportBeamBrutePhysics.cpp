#include "SupportBeamBrute.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
struct FBruteBodySpec
{
    const TCHAR* Bone;
    const TCHAR* EndBone;
    float RadiusCm;
    float MassKg;
    float ExtraLengthCm;
};

struct FBruteJointSpec
{
    float Swing1Deg;
    float Swing2Deg;
    float TwistDeg;
    float HingeOffsetDeg;
};

FBruteJointSpec BruteJointLimits(FName BoneName)
{
    const FString S = BoneName.ToString();
    if (S == TEXT("Spine02"))        return {14.f, 10.f,  8.f,  0.f};
    if (S == TEXT("Spine01"))        return {14.f, 10.f,  8.f,  0.f};
    if (S == TEXT("Spine"))          return {16.f, 12.f, 10.f,  0.f};
    if (S == TEXT("neck"))           return {16.f, 12.f, 12.f,  0.f};
    if (S == TEXT("Head"))           return {22.f, 16.f, 18.f,  0.f};
    if (S.Contains(TEXT("UpLeg")))   return {46.f, 20.f, 14.f, 22.f};
    if (S.EndsWith(TEXT("Leg")))     return {54.f,  6.f,  8.f, 52.f}; // Strictly one-way backward knee hinge
    if (S.Contains(TEXT("Foot")))    return {22.f, 12.f, 10.f,  0.f};
    if (S.Contains(TEXT("ForeArm"))) return {56.f,  8.f, 20.f, 54.f}; // Strictly one-way forward elbow hinge
    if (S.EndsWith(TEXT("Arm")))     return {62.f, 44.f, 26.f, 28.f};
    if (S.Contains(TEXT("Hand")))    return {22.f, 14.f, 12.f,  0.f};
    return {18.f, 12.f, 10.f, 0.f};
}

struct FBruteRefCapsule
{
    FVector Center;
    FVector HalfAxis;
    double Radius;
};
} // namespace

bool ASupportBeamBrute::PrepareBrutePhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
    if (!InMesh || !InMesh->GetPhysicsAsset()) return false;
    UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
    const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
    if (!bApply) return true;
    if (Ref.FindBoneIndex(TEXT("SupportBeamBruteRoot")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("Hips")) == INDEX_NONE)
        return false;

    TArray<FTransform> Frames = Ref.GetRefBonePose();
    for (int32 I = 0; I < Frames.Num(); ++I)
        if (Ref.GetParentIndex(I) >= 0) Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];

    auto BonePos = [&](const TCHAR* Name) -> FVector
    {
        const int32 Idx = Ref.FindBoneIndex(Name);
        return Idx != INDEX_NONE ? Frames[Idx].GetLocation() : FVector::ZeroVector;
    };

    const FVector Upright = (BonePos(TEXT("Spine")) - BonePos(TEXT("Hips"))).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const FVector AcrossL = (BonePos(TEXT("LeftArm")) - BonePos(TEXT("RightArm"))).GetSafeNormal(UE_SMALL_NUMBER, FVector::LeftVector);
    FVector Forward = FVector::CrossProduct(Upright, AcrossL).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
    if (Ref.FindBoneIndex(TEXT("LeftToeBase")) != INDEX_NONE && Ref.FindBoneIndex(TEXT("LeftFoot")) != INDEX_NONE)
    {
        const FVector ToeDir = (BonePos(TEXT("LeftToeBase")) - BonePos(TEXT("LeftFoot"))).GetSafeNormal2D();
        if (!ToeDir.IsNearlyZero() && FVector::DotProduct(Forward, ToeDir) < 0.0) Forward = -Forward;
    }
    FVector LeftDir = FVector::CrossProduct(Forward, Upright).GetSafeNormal(UE_SMALL_NUMBER, AcrossL);
    if (FVector::DotProduct(LeftDir, AcrossL) < 0.0) LeftDir = -LeftDir;
    const FVector RightDir = -LeftDir;

    Asset->Modify();
    Asset->SkeletalBodySetups.Reset();
    Asset->ConstraintSetup.Reset();
    Asset->CollisionDisableTable.Reset();

    // 1) No-collision container root body
    {
        auto* Root = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Root->BoneName = TEXT("SupportBeamBruteRoot");
        Root->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Root->PhysicsType = PhysType_Default;
        Root->bConsiderForBounds = false;
        FKSphereElem Sphere;
        const double RootScale = FMath::Max(0.01, Frames[Ref.FindBoneIndex(TEXT("SupportBeamBruteRoot"))].GetScale3D().GetAbsMax());
        Sphere.Radius = 1.f / RootScale;
        Root->AggGeom.SphereElems.Add(Sphere);
        Root->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Root->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Root->DefaultInstance.SetMassOverride(1.f);
        Root->InvalidatePhysicsData();
        Root->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Root);
    }

    // 2) 18 Scaled 218 cm Brute Combat & Ragdoll Bodies (~170 kg total!)
    static const FBruteBodySpec Specs[] = {
        {TEXT("Hips"),          TEXT("Spine02"),          17.5f, 24.0f,  0.0f},
        {TEXT("Spine02"),       TEXT("Spine01"),          19.0f, 22.0f,  0.0f},
        {TEXT("Spine01"),       TEXT("Spine"),            20.5f, 24.0f,  0.0f},
        {TEXT("Spine"),         TEXT("neck"),             21.5f, 26.0f,  0.0f},
        {TEXT("neck"),          TEXT("Head"),              9.5f,  4.5f,  0.0f},
        {TEXT("Head"),          TEXT("head_end"),         13.8f,  9.0f,  0.0f},
        {TEXT("LeftArm"),       TEXT("LeftForeArm"),       9.5f,  8.0f,  0.0f},
        {TEXT("RightArm"),      TEXT("RightForeArm"),      9.5f,  8.0f,  0.0f},
        {TEXT("LeftForeArm"),   TEXT("LeftHand"),          8.2f,  6.0f,  0.0f},
        {TEXT("RightForeArm"),  TEXT("RightHand"),         8.2f,  6.0f,  0.0f},
        {TEXT("LeftHand"),      TEXT("LeftHandMiddle1"),   6.5f,  2.5f,  5.5f},
        {TEXT("RightHand"),     TEXT("RightHandMiddle1"),  6.5f,  2.5f,  5.5f},
        {TEXT("LeftUpLeg"),     TEXT("LeftLeg"),          12.0f, 14.0f,  0.0f},
        {TEXT("RightUpLeg"),    TEXT("RightLeg"),         12.0f, 14.0f,  0.0f},
        {TEXT("LeftLeg"),       TEXT("LeftFoot"),          9.5f,  8.5f,  0.0f},
        {TEXT("RightLeg"),      TEXT("RightFoot"),         9.5f,  8.5f,  0.0f},
        {TEXT("LeftFoot"),      TEXT("LeftToeBase"),       7.2f,  4.0f,  7.0f},
        {TEXT("RightFoot"),     TEXT("RightToeBase"),      7.2f,  4.0f,  7.0f},
    };

    TArray<FBruteRefCapsule> RefCapsules;
    RefCapsules.Add({BonePos(TEXT("SupportBeamBruteRoot")), FVector::ZeroVector, 1.0});

    for (const FBruteBodySpec& Spec : Specs)
    {
        const int32 BoneIdx = Ref.FindBoneIndex(Spec.Bone);
        if (BoneIdx == INDEX_NONE) continue;
        const FTransform& BoneFrame = Frames[BoneIdx];
        const double BoneScale = FMath::Max(0.01, BoneFrame.GetScale3D().GetAbsMax());
        const FVector Start = BoneFrame.GetLocation();
        const int32 EndIdx = Ref.FindBoneIndex(Spec.EndBone);
        FVector End = EndIdx != INDEX_NONE ? Frames[EndIdx].GetLocation() : (Start + Upright * 16.0);
        FVector Axis = (End - Start).GetSafeNormal(UE_SMALL_NUMBER, Upright);
        if (Spec.ExtraLengthCm > 0.f) End += Axis * Spec.ExtraLengthCm;

        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = Spec.Bone;
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->PhysicsType = PhysType_Default;

        if (FName(Spec.Bone) == TEXT("Head"))
        {
            // Center head sphere dead inside the forward-leaning skull between neck/Head pivot and head_end crown!
            const FVector HeadCenter = FMath::Lerp(Start, End, 0.62f);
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

            if (FName(Spec.Bone) == TEXT("Spine") &&
                Ref.FindBoneIndex(TEXT("LeftArm")) != INDEX_NONE &&
                Ref.FindBoneIndex(TEXT("RightArm")) != INDEX_NONE)
            {
                const FVector L = BonePos(TEXT("LeftArm"));
                const FVector R = BonePos(TEXT("RightArm"));
                FKSphylElem Bar;
                Bar.Center = BoneFrame.InverseTransformPosition((L + R) * 0.5);
                Bar.Rotation = FRotationMatrix::MakeFromZ(BoneFrame.InverseTransformVectorNoScale((L - R).GetSafeNormal())).Rotator();
                Bar.Radius = 13.5 / BoneScale;
                Bar.Length = FMath::Max(0.0, FVector::Distance(L, R) - 27.0) / BoneScale;
                Body->AggGeom.SphylElems.Add(Bar);
            }
        }

        FBodyInstance& Inst = Body->DefaultInstance;
        Inst.SetCollisionProfileName(TEXT("Ragdoll"));
        Inst.SetResponseToChannel(ECC_Visibility, ECR_Block);
        Inst.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Inst.LinearDamping = 0.45f;
        Inst.AngularDamping = 2.2f;
        Inst.SetMassOverride(Spec.MassKg);
        Inst.bUseCCD = true;
        Inst.SetPositionSolverIterationCount(24);
        Inst.SetVelocitySolverIterationCount(12);
        Inst.SetMaxDepenetrationVelocity(60.f);
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
    }
    Asset->UpdateBodySetupIndexMap();

    // 3) One-way anatomical hinge joints
    for (int32 I = 1; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        const FName Name = Asset->SkeletalBodySetups[I]->BoneName;
        const int32 Bone = Ref.FindBoneIndex(Name);
        int32 Parent = Ref.GetParentIndex(Bone);
        while (Parent >= 0 && Asset->FindBodyIndex(Ref.GetBoneName(Parent)) == INDEX_NONE)
            Parent = Ref.GetParentIndex(Parent);
        if (Parent < 0) continue;
        const FName ParentName = Ref.GetBoneName(Parent);
        const bool bRootJoint = (ParentName == TEXT("SupportBeamBruteRoot"));

        FVector Shaft = RefCapsules[I].HalfAxis.GetSafeNormal();
        if (Shaft.IsNearlyZero())
            Shaft = (Frames[Bone].GetLocation() - Frames[Parent].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, Upright);

        const FString NS = Name.ToString();
        const bool bLeft = NS.StartsWith(TEXT("Left"));
        FVector BendDir = Forward;
        if (NS.EndsWith(TEXT("Leg")) && !NS.Contains(TEXT("UpLeg"))) BendDir = -Forward;
        else if (NS.Contains(TEXT("ForeArm"))) BendDir = (Forward * 0.85 + (bLeft ? RightDir : LeftDir) * 0.52).GetSafeNormal();
        else if (NS.EndsWith(TEXT("Arm"))) BendDir = (Forward * 0.58 - Upright * 0.81).GetSafeNormal();
        else if (NS.Contains(TEXT("Foot")) || FMath::Abs(FVector::DotProduct(Shaft, Forward)) > 0.92) BendDir = Upright;
        BendDir = (BendDir - Shaft * FVector::DotProduct(BendDir, Shaft)).GetSafeNormal(UE_SMALL_NUMBER, Upright);

        const FQuat ChildAnchorQ = FRotationMatrix::MakeFromXY(Shaft, BendDir).ToQuat();
        const FBruteJointSpec Lim = BruteJointLimits(Name);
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

    // 4) Suppress rest-pose overlaps & internal torso/thigh wedging
    for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        for (int32 J = I + 1; J < Asset->SkeletalBodySetups.Num(); ++J)
        {
            const FName NA = Asset->SkeletalBodySetups[I]->BoneName;
            const FName NB = Asset->SkeletalBodySetups[J]->BoneName;
            bool bDisable = (NA == TEXT("SupportBeamBruteRoot") || NB == TEXT("SupportBeamBruteRoot"));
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
                const FBruteRefCapsule& CA = RefCapsules[I];
                const FBruteRefCapsule& CB = RefCapsules[J];
                FVector NearA, NearB;
                FMath::SegmentDistToSegmentSafe(CA.Center - CA.HalfAxis, CA.Center + CA.HalfAxis,
                    CB.Center - CB.HalfAxis, CB.Center + CB.HalfAxis, NearA, NearB);
                bDisable = FVector::DistSquared(NearA, NearB) < FMath::Square(CA.Radius + CB.Radius + 2.0);
            }
            if (bDisable) Asset->DisableCollision(I, J);
        }
    }

    Asset->UpdateBoundsBodiesArray();
    Asset->MarkPackageDirty();
    UE_LOG(LogTemp, Display, TEXT("SUPPORT_BEAM_BRUTE_PHYSICS_PREPARED bodies=%d constraints=%d"),
        Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
    return true;
#else
    return false;
#endif
}
