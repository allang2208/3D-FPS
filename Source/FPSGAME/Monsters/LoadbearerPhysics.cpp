#include "LoadbearerLord.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#endif

bool ALoadbearerLord::PrepareLoadbearerPhysics(USkeletalMesh* AssetMesh)
{
#if WITH_EDITOR
    if(!AssetMesh) return false;
    const bool bUnbound=AssetMesh->GetPathName()==TEXT("/Game/Monsters/Loadbearer/Phase2V19/SK_LB_Unbound.SK_LB_Unbound");
    if(!bUnbound && AssetMesh->GetPathName()!=TEXT("/Game/Monsters/Loadbearer/SK_Loadbearer.SK_Loadbearer")) return false;
    UPhysicsAsset* PA=AssetMesh->GetPhysicsAsset();
    const TCHAR* Expected=bUnbound ? TEXT("/Game/Monsters/Loadbearer/Phase2V19/PA_LB_Unbound.PA_LB_Unbound") :
        TEXT("/Game/Monsters/Loadbearer/SK_Loadbearer_PhysicsAsset.SK_Loadbearer_PhysicsAsset");
    if(!PA || PA->GetPathName()!=Expected) return false;
    const auto& Ref=AssetMesh->GetRefSkeleton();
    TArray<FTransform> Frames=Ref.GetRefBonePose();
    for(int32 I=1; I<Frames.Num(); ++I) Frames[I]*=Frames[Ref.GetParentIndex(I)];
    struct FSegment { FName Bone,End;float Radius,Kg,Flex,Side,Roll; };
    TArray<FSegment> Rig={
        {TEXT("root"),TEXT("root"),1,1,0,0,0},
        {TEXT("pelvis"),TEXT("spine"),42,40,0,0,0},
        {TEXT("spine"),TEXT("chest"),47,35,21,15,14},
        {TEXT("chest"),TEXT("neck"),55,47,19,15,13},
        {TEXT("neck"),TEXT("head"),29,12,23,19,18},
        {TEXT("head"),TEXT("head"),25,11,26,18,15},
        {TEXT("stele"),TEXT("crown"),43,89,0,0,0},
        {TEXT("upperarm_r"),TEXT("lowerarm_r"),27,14,69,52,30},
        {TEXT("lowerarm_r"),TEXT("hand_r"),23,12,68,13,15},
        {TEXT("hand_r"),TEXT("middle_03_r"),19,6,42,24,18},
        {TEXT("upperarm_l"),TEXT("lowerarm_l"),24,14,69,52,30},
        {TEXT("lowerarm_l"),TEXT("hand_l"),21,12,68,13,15},
        {TEXT("hand_l"),TEXT("middle_03_l"),19,6,42,24,18},
        {TEXT("thigh_r"),TEXT("calf_r"),28,20,59,38,26},
        {TEXT("calf_r"),TEXT("foot_r"),20,12,68,10,9},
        {TEXT("foot_r"),TEXT("ball_r"),17,6,31,19,10},
        {TEXT("thigh_l"),TEXT("calf_l"),28,20,59,38,26},
        {TEXT("calf_l"),TEXT("foot_l"),20,12,68,10,9},
        {TEXT("foot_l"),TEXT("ball_l"),17,6,31,19,10}
    };
    // Keep the original attachment bone but remove its three hit boxes and welded
    // joint from the cut body's separate PA. Constraint indices follow the filtered array.
    if(bUnbound) Rig.RemoveAll([](const FSegment& S){return S.Bone==TEXT("stele");});
    for(const auto& S:Rig)
        if(Ref.FindBoneIndex(S.Bone)<0 || Ref.FindBoneIndex(S.End)<0) return false;
    PA->Modify();
    PA->SkeletalBodySetups.Reset();PA->ConstraintSetup.Reset();PA->CollisionDisableTable.Reset();
    const auto Pos=[&](FName N){return Frames[Ref.FindBoneIndex(N)].GetLocation();};
    const FVector Forward=(Pos(TEXT("head"))-Pos(TEXT("neck"))).GetSafeNormal2D();
    const FVector Up=FVector::UpVector;
    for(const auto& S:Rig)
    {
        const auto& F=Frames[Ref.FindBoneIndex(S.Bone)];
        auto* Body=NewObject<USkeletalBodySetup>(PA,NAME_None,RF_Transactional);
        Body->BoneName=S.Bone;
        Body->PhysicsType=PhysType_Default;
        Body->CollisionTraceFlag=CTF_UseSimpleAsComplex;
        auto Cap=[&](const FVector& A,const FVector& B,float R)
        {
            FKSphylElem Shape;
            Shape.Center=F.InverseTransformPosition((A+B)*.5);
            Shape.Rotation=FRotationMatrix::MakeFromZ(F.InverseTransformVectorNoScale(B-A)).Rotator();
            Shape.Radius=R;Shape.Length=FMath::Max(.1f,float((B-A).Size())-1.55f*R);
            Body->AggGeom.SphylElems.Add(Shape);
        };
        const FVector A=Pos(S.Bone),B=Pos(S.End);
        if(S.Bone==TEXT("root"))
        {
            FKSphereElem Shell;Shell.Radius=1.f;Body->AggGeom.SphereElems.Add(Shell);
            Body->bConsiderForBounds=false;
        }
        else if(S.Bone==TEXT("stele"))
        {
            // Three diminishing boxes on a single welded body follow the taper, not the silhouette's AABB.
            const FQuat Q=FRotationMatrix::MakeFromZX(B-A,FVector::CrossProduct(Up,Forward)).ToQuat();
            for(int32 I=0; I<3; ++I)
            {
                FKBoxElem Box;
                Box.Center=F.InverseTransformPosition(FMath::Lerp(A,B,(I+.5)/3.));
                Box.Rotation=(F.GetRotation().Inverse()*Q).Rotator();
                Box.X=92.f-31.f*I; Box.Y=78.f-28.f*I; Box.Z=float((B-A).Size()/3.)+1.5f;
                Body->AggGeom.BoxElems.Add(Box);
            }
        }
        else if(S.Bone==TEXT("head")) Cap(A,A+Forward*41.-Up*7.,S.Radius);
        else if(S.Bone==TEXT("pelvis")) Cap(A-Up*25.,B,S.Radius);
        else if(S.Bone==TEXT("chest")) Cap(A-Forward*18.,B+Forward*4.,S.Radius);
        else if(S.Bone==TEXT("foot_l") || S.Bone==TEXT("foot_r")) Cap(A,B+Forward*15.+Up*5.,S.Radius);
        else Cap(A,B,S.Radius);
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn,ECR_Ignore);
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility,ECR_Block);
        if(S.Bone==TEXT("root")) Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Body->DefaultInstance.SetMassOverride(S.Kg);
        Body->DefaultInstance.SetMaxDepenetrationVelocity(64.f);
        Body->InvalidatePhysicsData();Body->CreatePhysicsMeshes();
        PA->SkeletalBodySetups.Add(Body);
    }
    PA->UpdateBodySetupIndexMap();
    for(int32 I=1; I<PA->SkeletalBodySetups.Num(); ++I)
    {
        const auto& S=Rig[I];
        const int32 J=Ref.FindBoneIndex(S.Bone);
        int32 P=Ref.GetParentIndex(J);
        while(P>=0 && PA->FindBodyIndex(Ref.GetBoneName(P))<0) P=Ref.GetParentIndex(P);
        if(P<0) return false;
        auto* Joint=NewObject<UPhysicsConstraintTemplate>(PA,NAME_None,RF_Transactional);
        auto& C=Joint->DefaultInstance;
        C.JointName=C.ConstraintBone1=S.Bone;
        C.ConstraintBone2=Ref.GetBoneName(P);
        FVector Axis=(Pos(S.End)-Pos(S.Bone)).GetSafeNormal(UE_SMALL_NUMBER,Forward);
        FVector Bend=FMath::Abs(Axis.Z)>.48 ? Forward : Up;
        if(S.Bone==TEXT("calf_l") || S.Bone==TEXT("calf_r")) Bend=-Forward;
        const FQuat Basis=FRotationMatrix::MakeFromXY(Axis,Bend).ToQuat();
        const bool bHinge=S.Side>0 && S.Side<=13 && S.Flex>50;
        const FQuat Bias=bHinge ? FQuat(FVector::UpVector,FMath::DegreesToRadians(24.)) : FQuat::Identity;
        const FTransform Frame(Basis,Pos(S.Bone));
        C.SetRefFrame(EConstraintFrame::Frame1,Frame.GetRelativeTransform(Frames[J]));
        C.SetRefFrame(EConstraintFrame::Frame2,FTransform(Basis*Bias,Pos(S.Bone)).GetRelativeTransform(Frames[P]));
        C.SetLinearXLimit(LCM_Locked,0);C.SetLinearYLimit(LCM_Locked,0);C.SetLinearZLimit(LCM_Locked,0);
        C.SetAngularSwing1Limit(S.Flex>0?ACM_Limited:ACM_Locked,S.Flex);
        C.SetAngularSwing2Limit(S.Side>0?ACM_Limited:ACM_Locked,S.Side);
        C.SetAngularTwistLimit(S.Roll>0?ACM_Limited:ACM_Locked,S.Roll);
        C.SetDisableCollision(true);
        C.SetProjectionParams(true,.25f,.18f,2.f,15.f);
        PA->ConstraintSetup.Add(Joint);
        // Overlapping hides, stone and folded legs share a single skin. Keep world contact only.
        for(int32 K=0;K<I;++K) PA->DisableCollision(I,K);
    }
    PA->UpdateBoundsBodiesArray();PA->RefreshPhysicsAssetChange();
    PA->PreviewSkeletalMesh=AssetMesh;PA->MarkPackageDirty();
    return PA->ConstraintSetup.Num()+1==Rig.Num();
#else
    return false;
#endif
}

FString ALoadbearerLord::InspectLoadbearer(USkeletalMesh* AssetMesh)
{
#if WITH_EDITOR
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!AssetMesh || !AssetMesh->GetImportedModel() || !AssetMesh->GetPhysicsAsset()) return TEXT("{}");
    auto Report=MakeShared<FJsonObject>();
    const auto& Ref=AssetMesh->GetRefSkeleton();
    TArray<FTransform> Frames=Ref.GetRefBonePose();
    for(int32 I=1;I<Frames.Num();++I) Frames[I]*=Frames[Ref.GetParentIndex(I)];
    Report->SetNumberField(TEXT("bone_count"),Ref.GetNum());
    Report->SetBoolField(TEXT("nanite"),AssetMesh->GetNaniteSettings().bEnabled);
    Report->SetNumberField(TEXT("height_cm"),AssetMesh->GetImportedBounds().BoxExtent.Z*2.);
    Report->SetNumberField(TEXT("material_slots"),AssetMesh->GetMaterials().Num());
    if(!AssetMesh->GetMaterials().IsEmpty())
        Report->SetStringField(TEXT("bound_material"),GetNameSafe(AssetMesh->GetMaterials()[0].MaterialInterface.Get()));
    for(FName N:{FName(TEXT("head")),FName(TEXT("grip_r")),FName(TEXT("grip_l")),FName(TEXT("pelvis")),FName(TEXT("crown"))})
    {
        const int32 Index=Ref.FindBoneIndex(N);
        if(Index>=0)Report->SetStringField(N.ToString(),Frames[Index].GetLocation().ToString());
    }
    const auto* PA=AssetMesh->GetPhysicsAsset();
    int32 Shapes=0;
    for(const auto& Body:PA->SkeletalBodySetups) Shapes+=Body->AggGeom.GetElementCount();
    Report->SetNumberField(TEXT("shapes"),Shapes);
    Report->SetNumberField(TEXT("bodies"),PA->SkeletalBodySetups.Num());
    Report->SetNumberField(TEXT("constraints"),PA->ConstraintSetup.Num());
    TArray<TSharedPtr<FJsonValue>> Levels;
    for(const auto& L:AssetMesh->GetImportedModel()->LODModels)
    {
        auto Row=MakeShared<FJsonObject>();
        int32 Triangles=0, MaxWeights=0;
        TSet<int32> Weighted;
        for(const auto& Section:L.Sections)
        {
            Triangles+=Section.NumTriangles;
            for(const auto& V:Section.SoftVertices)
            {
                int32 Count=0;
                for(int32 J=0;J<MAX_TOTAL_INFLUENCES;++J)
                    if(V.InfluenceWeights[J]>0) {Weighted.Add(Section.BoneMap[V.InfluenceBones[J]]);++Count;}
                MaxWeights=FMath::Max(MaxWeights,Count);
            }
        }
        int32 FingerCount=0;
        for(int32 Index:Weighted)
        {
            const FString Name=Ref.GetBoneName(Index).ToString();
            if(Name.StartsWith(TEXT("thumb_")) || Name.StartsWith(TEXT("index_")) ||
                Name.StartsWith(TEXT("middle_")) || Name.StartsWith(TEXT("ring_")) || Name.StartsWith(TEXT("pinky_"))) ++FingerCount;
        }
        Row->SetNumberField(TEXT("weighted_finger_bones"),FingerCount);
        Row->SetNumberField(TEXT("triangles"),Triangles);
        Row->SetNumberField(TEXT("vertices"),L.NumVertices);
        Row->SetNumberField(TEXT("sections"),L.Sections.Num());
        Row->SetNumberField(TEXT("influences"),MaxWeights);
        Levels.Add(MakeShared<FJsonValueObject>(Row));
    }
    Report->SetArrayField(TEXT("lods"),Levels);
    FString Json;
    auto Writer=TJsonWriterFactory<>::Create(&Json);
    FJsonSerializer::Serialize(Report,Writer);
    return Json;
#endif
    return TEXT("{}");
}
