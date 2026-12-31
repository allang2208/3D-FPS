#include "BriarHoodShotgunMonster.h"
#if WITH_EDITOR
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#endif

bool ABriarHoodShotgunMonster::PrepareBriarShotgunPhysics(USkeletalMesh* MeshAsset)
{
#if WITH_EDITOR
    if (!MeshAsset || !MeshAsset->GetPathName().StartsWith(TEXT("/Game/Monsters/BriarHoodShotgun/"))) return false;
    UPhysicsAsset* PA = MeshAsset->GetPhysicsAsset();
    if (!PA || !PA->GetPathName().StartsWith(TEXT("/Game/Monsters/BriarHoodShotgun/"))) return false;

    const FReferenceSkeleton& Ref = MeshAsset->GetRefSkeleton();
    TArray<FTransform> Rest = Ref.GetRefBonePose();
    for (int32 I = 0; I < Rest.Num(); ++I)
    {
        if (Ref.GetParentIndex(I) >= 0) Rest[I] *= Rest[Ref.GetParentIndex(I)];
    }

    struct FPart
    {
        FName Bone, End;
        float Radius, Mass;
        float Swing, Secondary, Twist, Offset;
    };

    // Identical 18-body anatomical humanoid ragdoll as BriarHood (minus shears, plus independent 725 gun body).
    const FPart Parts[] = {
        {TEXT("pelvis"), TEXT("spine_01"), 17, 15, 0, 0, 0, 0},
        {TEXT("spine_01"), TEXT("spine_02"), 17, 9, 16, 14, 12, 0},
        {TEXT("spine_02"), TEXT("spine_03"), 17, 11, 18, 14, 12, 0},
        {TEXT("spine_03"), TEXT("neck_01"), 17, 11, 17, 13, 12, 0},
        {TEXT("neck_01"), TEXT("head"), 9, 2, 18, 15, 14, 0},
        {TEXT("head"), TEXT("head"), 14, 6, 27, 20, 24, 0},
        {TEXT("upperarm_l"), TEXT("lowerarm_l"), 9, 3.6f, 70, 46, 36, 27},
        {TEXT("upperarm_r"), TEXT("lowerarm_r"), 9, 3.6f, 70, 46, 36, 27},
        {TEXT("lowerarm_l"), TEXT("hand_l"), 8, 2.2f, 60, 11, 23, 46},
        {TEXT("lowerarm_r"), TEXT("hand_r"), 8, 2.2f, 60, 11, 23, 46},
        {TEXT("hand_l"), TEXT("middle_01_l"), 6, 1.1f, 28, 20, 22, 0},
        {TEXT("hand_r"), TEXT("middle_01_r"), 6, 1.1f, 28, 20, 22, 0},
        {TEXT("thigh_l"), TEXT("calf_l"), 11, 8, 56, 25, 20, 22},
        {TEXT("thigh_r"), TEXT("calf_r"), 11, 8, 56, 25, 20, 22},
        {TEXT("calf_l"), TEXT("foot_l"), 8, 4, 55, 7, 10, 47},
        {TEXT("calf_r"), TEXT("foot_r"), 8, 4, 55, 7, 10, 47},
        {TEXT("foot_l"), TEXT("ball_l"), 6, 1.8f, 25, 13, 12, 0},
        {TEXT("foot_r"), TEXT("ball_r"), 6, 1.8f, 25, 13, 12, 0}
    };

    for (const auto& Part : Parts)
    {
        if (Ref.FindBoneIndex(Part.Bone) < 0 || Ref.FindBoneIndex(Part.End) < 0) return false;
    }
    for (FName Required : {FName(TEXT("root")), FName(TEXT("WPN_root")), FName(TEXT("WPN_SOCKET_Muzzle"))})
    {
        if (Ref.FindBoneIndex(Required) < 0) return false;
    }

    auto Pos = [&](FName Key) { return Rest[Ref.FindBoneIndex(Key)].GetLocation(); };
    const FVector Up = FVector::UpVector;
    const FVector Front = ((Pos(TEXT("ball_l")) - Pos(TEXT("foot_l"))) + (Pos(TEXT("ball_r")) - Pos(TEXT("foot_r")))).GetSafeNormal2D();
    const FVector Left = (Pos(TEXT("upperarm_l")) - Pos(TEXT("upperarm_r"))).GetSafeNormal2D();

    PA->Modify();
    PA->SkeletalBodySetups.Reset();
    PA->ConstraintSetup.Reset();
    PA->CollisionDisableTable.Reset();

    struct FVolume { FVector Centre, Half; float Radius; };
    TArray<FVolume> Volumes;

    auto Body = [&](FName Key, FVector A, FVector B, float Radius, float Mass, bool bTool = false)
    {
        const FTransform& RefFrame = Rest[Ref.FindBoneIndex(Key)];
        const float Scale = FMath::Max(.01f, float(RefFrame.GetScale3D().GetAbsMax()));
        auto* Setup = NewObject<USkeletalBodySetup>(PA, NAME_None, RF_Transactional);
        Setup->BoneName = Key;
        Setup->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Setup->PhysicsType = PhysType_Default;
        Setup->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Setup->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Setup->DefaultInstance.SetResponseToChannel(ECC_Visibility, bTool ? ECR_Ignore : ECR_Block);
        Setup->DefaultInstance.SetMassOverride(Mass);
        Setup->DefaultInstance.bUseCCD = true;
        Setup->DefaultInstance.SetMaxDepenetrationVelocity(58.f);

        const FVector Dir = (B - A).GetSafeNormal(UE_SMALL_NUMBER, Up);
        const float Length = FMath::Max(1.f, float(FVector::Distance(A, B)) - 2 * Radius);
        const FVector Mid = .5 * (A + B);

        FKSphylElem Shape;
        Shape.Center = RefFrame.InverseTransformPosition(Mid);
        Shape.Rotation = FRotationMatrix::MakeFromZ(RefFrame.InverseTransformVectorNoScale(Dir)).Rotator();
        Shape.Length = Length / Scale;
        Shape.Radius = Radius / Scale;
        if (bTool) Shape.SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
        if (Key == TEXT("root"))
        {
            Shape.SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Setup->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Setup->bConsiderForBounds = false;
        }
        Setup->AggGeom.SphylElems.Add(Shape);
        Setup->InvalidatePhysicsData();
        Setup->CreatePhysicsMeshes();
        PA->SkeletalBodySetups.Add(Setup);
        Volumes.Add({Mid, Dir * (Length * .5), Radius});
    };

    Body(TEXT("root"), Pos(TEXT("root")), Pos(TEXT("root")), 1.f, 1.f);
    for (const auto& Part : Parts)
    {
        FVector A = Pos(Part.Bone), B = Pos(Part.End);
        if (Part.Bone == TEXT("head")) { A += Front * 6.; B = A + Up * 27.; }
        if (Part.Bone == TEXT("spine_03")) { A -= Left * 11.; B = A + Left * 22.; }
        Body(Part.Bone, A, B, Part.Radius, Part.Mass);
    }

    // Independent 725 shotgun physics-only ragdoll capsule (never blocks live weapon traces).
    const FVector WpnPivot = Pos(TEXT("WPN_root"));
    const FVector MuzzlePos = Pos(TEXT("WPN_SOCKET_Muzzle"));
    const FVector GunAxis = (MuzzlePos - WpnPivot).GetSafeNormal(UE_SMALL_NUMBER, Front);
    Body(TEXT("WPN_root"), WpnPivot - GunAxis * 38., MuzzlePos, 5.2f, 3.6f, true);

    PA->UpdateBodySetupIndexMap();

    for (const auto& Part : Parts)
    {
        const int32 Child = Ref.FindBoneIndex(Part.Bone);
        int32 Parent = Ref.GetParentIndex(Child);
        while (Parent >= 0 && PA->FindBodyIndex(Ref.GetBoneName(Parent)) == INDEX_NONE)
        {
            Parent = Ref.GetParentIndex(Parent);
        }
        if (Parent < 0) return false;
        const FName ParentName = Ref.GetBoneName(Parent);
        FVector Axis = (Pos(Part.End) - Pos(Part.Bone)).GetSafeNormal(UE_SMALL_NUMBER, Up);
        const FString Name = Part.Bone.ToString();
        FVector Bend = Name.StartsWith(TEXT("calf_")) ? -Front : Front;
        if (Name.StartsWith(TEXT("lowerarm_"))) Bend = Front + Left * (Name.EndsWith(TEXT("_l")) ? -.48 : .48);
        if (FMath::Abs(Axis.Dot(Bend)) > .95) Bend = Up;
        const FQuat Q = FRotationMatrix::MakeFromXY(Axis, Bend).ToQuat();
        const FQuat P = (Q * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Part.Offset))).GetNormalized();

        auto* Joint = NewObject<UPhysicsConstraintTemplate>(PA, NAME_None, RF_Transactional);
        FConstraintInstance& C = Joint->DefaultInstance;
        C.JointName = Part.Bone;
        C.ConstraintBone1 = Part.Bone;
        C.ConstraintBone2 = ParentName;
        C.SetRefFrame(EConstraintFrame::Frame1, FTransform(Q, Pos(Part.Bone)).GetRelativeTransform(Rest[Child]));
        C.SetRefFrame(EConstraintFrame::Frame2, FTransform(P, Pos(Part.Bone)).GetRelativeTransform(Rest[Parent]));
        C.SetLinearXLimit(LCM_Locked, 0);
        C.SetLinearYLimit(LCM_Locked, 0);
        C.SetLinearZLimit(LCM_Locked, 0);
        C.SetAngularSwing1Limit(Part.Swing > 0 ? ACM_Limited : ACM_Locked, Part.Swing);
        C.SetAngularSwing2Limit(Part.Secondary > 0 ? ACM_Limited : ACM_Locked, Part.Secondary);
        C.SetAngularTwistLimit(Part.Twist > 0 ? ACM_Limited : ACM_Locked, Part.Twist);
        C.SetDisableCollision(true);
        C.SetProjectionParams(true, .25f, .22f, 1.8f, 10.f);
        Joint->SetDefaultProfile(C);
        PA->ConstraintSetup.Add(Joint);
        PA->DisableCollision(PA->FindBodyIndex(Part.Bone), PA->FindBodyIndex(ParentName));
    }

    for (int32 I = 0; I < Volumes.Num(); ++I)
    {
        for (int32 J = I + 1; J < Volumes.Num(); ++J)
        {
            const auto& A = Volumes[I];
            const auto& B = Volumes[J];
            FVector L, R;
            FMath::SegmentDistToSegmentSafe(A.Centre - A.Half, A.Centre + A.Half, B.Centre - B.Half, B.Centre + B.Half, L, R);
            if (I == 0 || J == Volumes.Num() - 1 || FVector::Dist(L, R) < A.Radius + B.Radius + 2.)
            {
                PA->DisableCollision(I, J);
            }
        }
    }

    PA->UpdateBoundsBodiesArray();
    PA->PreviewSkeletalMesh = MeshAsset;
    PA->MarkPackageDirty();
    MeshAsset->MarkPackageDirty();
    return true;
#else
    return false;
#endif
}
