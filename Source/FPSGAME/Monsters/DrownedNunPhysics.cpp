#include "DrownedNunLord.h"
#include "DrownedNunClothingAsset.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "ClothingAssetFactory.h"
#include "ClothingAsset.h"
#include "ChaosCloth/ChaosClothConfig.h"
#include "LanternHuskClothingAsset.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Engine/SkeletalMesh.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#endif

#if WITH_EDITOR
// The generic prism fitter can select an exact but distant point on a folded surface.
// Reproject these few outliers on the closest triangle of the panel itself. Preserve
// a convex anchor and bounded normal/tangent offsets even when the elbow folds back.
static void BoundNunOffsets(FSkelMeshSection& Section,const UClothingAssetCommon* Cloth)
{
    const auto& Physical=Cloth->LodData[0].PhysicalMeshData;
    if(Section.ClothMappingDataLODs.IsEmpty())return;
    auto& Map=Section.ClothMappingDataLODs[0];
    if(Map.Num()!=Section.SoftVertices.Num())return;
    const auto* Maximum=Physical.FindWeightMap(EWeightMapTargetCommon::MaxDistance);
    int32 Count=0;
    for(int32 I=0;I<Map.Num();++I)
    {
        auto& B=Map[I];const auto Old=B.PositionBaryCoordsAndDist;
        if(B.SourceMeshVertIndices[3]==65535)continue;
        if(!Old.ContainsNaN()&&FMath::Abs(Old.W)<1.15f&&
            FMath::Max3(FMath::Abs(Old.X),FMath::Abs(Old.Y),FMath::Abs(Old.Z))<1.20f&&
            FMath::Min3(Old.X,Old.Y,Old.Z)>-.18f)continue;
        const auto& V=Section.SoftVertices[I];
        const FVector Target(V.Position);
        double Best=DBL_MAX;int32 Hit=-1;FVector Foot(0.);
        for(int32 J=0;J+2<Physical.Indices.Num();J+=3)
        {
            const FVector A(Physical.Vertices[Physical.Indices[J]]),C(Physical.Vertices[Physical.Indices[J+1]]),D(Physical.Vertices[Physical.Indices[J+2]]);
            if((C-A).Cross(D-A).SizeSquared()<1.e-9)continue;
            const FVector X=FMath::ClosestPointOnTriangleToPoint(Target,A,C,D);
            const double Dist=FVector::DistSquared(X,Target);
            if(Dist<Best){Best=Dist;Hit=J;Foot=X;}
        }
        if(Hit<0)continue;
        FVector P[3];
        for(int32 J=0;J<3;++J)
        {
            B.SourceMeshVertIndices[J]=uint16(Physical.Indices[Hit+J]);
            P[J]=FVector(Physical.Vertices[B.SourceMeshVertIndices[J]]);
        }
        const FVector Normal=(P[2]-P[0]).Cross(P[1]-P[0]).GetSafeNormal();
        FVector W=FMath::ComputeBaryCentric2D(Foot,P[0],P[1],P[2]).ComponentMax(FVector::ZeroVector);
        W/=FMath::Max(UE_SMALL_NUMBER,W.X+W.Y+W.Z);
        const float H=float(FMath::Clamp((Foot-Target).Dot(Normal),-.98,.98));
        B.PositionBaryCoordsAndDist=FVector4f(float(W.X),float(W.Y),float(W.Z),H);
        B.NormalBaryCoordsAndDist=B.PositionBaryCoordsAndDist;
        B.NormalBaryCoordsAndDist.W-=1.f;
        B.TangentBaryCoordsAndDist=B.PositionBaryCoordsAndDist;
        const float Step=1.f/FMath::Max(.50f,float((P[1]-P[0]).Size()));
        B.TangentBaryCoordsAndDist.X-=Step;B.TangentBaryCoordsAndDist.Y+=Step;
        float Skin=0.f;
        for(int32 J=0;J<3;++J)if(Maximum&&(*Maximum)[B.SourceMeshVertIndices[J]]<=0.f)Skin+=float(W[J]);
        B.SourceMeshVertIndices[3]=uint16(FMath::Clamp(FMath::RoundToInt(65535.f*Skin),0,65535));
        B.Weight=1.f;++Count;
    }
    UE_LOG(LogTemp,Display,TEXT("DN12 LOCAL REBIND %s %d"),*Cloth->GetName(),Count);
}
bool UDrownedNunClothingAsset::BindToSkeletalMesh(USkeletalMesh* Mesh,int32 LODIndex,int32 SectionIndex,int32 ClothLOD)
{
    if(!Super::BindToSkeletalMesh(Mesh,LODIndex,SectionIndex,ClothLOD))return false;
    if(ClothLOD==0 && Mesh && Mesh->GetImportedModel() && Mesh->GetImportedModel()->LODModels.IsValidIndex(LODIndex))
    {
        auto& Sections=Mesh->GetImportedModel()->LODModels[LODIndex].Sections;
        if(Sections.IsValidIndex(SectionIndex))BoundNunOffsets(Sections[SectionIndex],this);
    }
    return true;
}

// Refresh the six owned garments in place. No changes to the render mesh, skeleton,
// section order, unrelated collision bodies or animation packs.
static bool RefreshNunDrapes(USkeletalMesh* BodyMesh,USkeletalMesh* SimulationSource)
{
    if(BodyMesh->GetMeshClothingAssets().Num()!=6||!BodyMesh->GetImportedModel()||!SimulationSource->GetImportedModel())return false;
    auto FindSection=[](USkeletalMesh* M,const FString& Key)
    {
        const auto& All=M->GetImportedModel()->LODModels[0].Sections;
        for(int32 I=0;I<All.Num();++I)
        {
            const auto& Mat=M->GetMaterials()[All[I].MaterialIndex];
            if(Mat.ImportedMaterialSlotName.ToString()==Key||Mat.MaterialSlotName.ToString()==Key)return I;
        }
        return int32(INDEX_NONE);
    };
    struct FPanel { const TCHAR* Id;float FromZ,ToZ,Travel; };
    const FPanel Panels[]={{TEXT("Gown"),90,11,5.8f},{TEXT("Surcoat"),95,32,5.2f},
        {TEXT("SleeveL"),99,47,4.7f},{TEXT("SleeveR"),99,47,4.7f},
        {TEXT("Cape"),144,107,3.7f},{TEXT("Veil"),148,97,4.1f}};
    for(const auto& Panel:Panels)
    {
        const int32 Display=FindSection(BodyMesh,FString(TEXT("DN_Panel_"))+Panel.Id);
        const int32 Guide=FindSection(SimulationSource,FString(TEXT("DN_Cage_"))+Panel.Id);
        if(Display<0||Guide<0)return false;
        const FString Name=FString(TEXT("DN_Drape_"))+Panel.Id;
        const int32 Slot=BodyMesh->GetImportedModel()->LODModels[0].Sections[Display].CorrespondClothAssetIndex;
        if(!BodyMesh->GetMeshClothingAssets().IsValidIndex(Slot))return false;
        auto* Cloth=Cast<ULanternHuskClothingAsset>(BodyMesh->GetMeshClothingAssets()[Slot]);
        if(!Cloth||!Cloth->PhysicsAsset)return false;
        TStrongObjectPtr<UPhysicsAsset> Keep(Cloth->PhysicsAsset);
        UPhysicsAsset* Collision=Keep.Get();
        FSkeletalMeshClothBuildParams Params;
        Params.AssetName=Name+TEXT("_Fitted");Params.LodIndex=0;Params.SourceSection=Guide;
        Params.bRemoveFromMesh=false;Params.PhysicsAsset=Collision;
        TStrongObjectPtr<UClothingAssetCommon> Source(Cast<UClothingAssetCommon>(
            NewObject<UClothingAssetFactory>()->CreateFromSkeletalMesh(SimulationSource,Params)));
        if(!Source.IsValid()||Source->LodData.Num()!=1)return false;
        Cloth->Modify();
        Cloth->UnbindFromSkeletalMesh(BodyMesh,0,Display);
        if(!Cloth->IsA<UDrownedNunClothingAsset>())
        {
            // Retain Chaos options and the owned collision guide; replace only this garment slot.
            auto* NewCloth=NewObject<UDrownedNunClothingAsset>(BodyMesh,FName(*(Name+TEXT("_Fitted12"))),RF_Transactional);
            for(const auto& Pair:Cloth->ClothConfigs)
            {
                if(!Pair.Value)continue;
                UClothConfigBase* Config=Pair.Value;
                if(!Config->IsA<UChaosClothSharedSimConfig>())Config=DuplicateObject<UClothConfigBase>(Config,NewCloth);
                NewCloth->ClothConfigs.Add(Pair.Key,Config);
            }
            BodyMesh->GetMeshClothingAssets()[Slot]=NewCloth;
            Cloth=NewCloth;
        }
        Cloth->LodMap.Reset();
        Cloth->InitializeSimulationFrom(Source.Get());Cloth->PhysicsAsset=Collision;
        auto& LOD=Cloth->LodData[0];LOD.bUseMultipleInfluences=false;LOD.bSmoothTransition=true;
        auto& Physical=LOD.PhysicalMeshData;
        const int32 N=Physical.Vertices.Num();
        FPointWeightMap Distance(N);
        Distance.Name=TEXT("DN_WetTravel");Distance.bEnabled=true;
        Distance.CurrentTarget=uint8(EWeightMapTargetCommon::MaxDistance);
        for(int32 I=0;I<N;++I)
        {
            const float Z=Physical.Vertices[I].Z;
            const float T=FMath::SmoothStep(0.f,1.f,(Panel.FromZ-Z)/(Panel.FromZ-Panel.ToZ));
            Distance[I]=Panel.Travel*T*FMath::Clamp((Z-.6f)/8.f,0.f,1.f);
        }
        LOD.PointWeightMaps.Reset();LOD.PointWeightMaps.Add(MoveTemp(Distance));
        Cloth->ApplyParameterMasks(true);Cloth->RefreshBoneMapping(BodyMesh);
        Cloth->CalculateReferenceBoneIndex();Cloth->InvalidateAllCachedData();
        {
            FScopedSkeletalMeshPostEditChange Change(BodyMesh);
            BodyMesh->Modify();

            if(!Cloth->BindToSkeletalMesh(BodyMesh,0,Display,0))return false;
            auto& Model=BodyMesh->GetImportedModel()->LODModels[0];
            auto& Sec=Model.Sections[Display];auto& User=Model.UserSectionsData.FindOrAdd(Sec.OriginalDataSectionIndex);
            User.CorrespondClothAssetIndex=Sec.CorrespondClothAssetIndex=Slot;
            User.ClothingData=Sec.ClothingData;User.bDisabled=Sec.bDisabled=false;
            BodyMesh->InvalidateDeriveDataCacheGUID();BodyMesh->MarkPackageDirty();
        }
        FAssetCompilingManager::Get().FinishAllCompilation();
        UE_LOG(LogTemp,Display,TEXT("DN12 FIT %s on section %d, %d simulation vertices"),Panel.Id,Display,N);
    }
    return true;
}
#endif

bool ADrownedNunLord::PrepareNunPhysics(USkeletalMesh* MeshAsset,USkeletalMesh* SimulationSource)
{
#if WITH_EDITOR
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!SimulationSource||!MeshAsset||SimulationSource->GetSkeleton()!=MeshAsset->GetSkeleton())return false;
    if(!MeshAsset||!MeshAsset->GetPathName().StartsWith(TEXT("/Game/Monsters/DrownedNun/")))return false;
    UPhysicsAsset* PA=MeshAsset->GetPhysicsAsset();
    if(!PA||!PA->GetPathName().StartsWith(TEXT("/Game/Monsters/DrownedNun/")))return false;
    if(SimulationSource->GetName()==TEXT("SK_DN_FittedCages")&&!MeshAsset->GetMeshClothingAssets().IsEmpty())
        return RefreshNunDrapes(MeshAsset,SimulationSource);
    const FReferenceSkeleton& Ref=MeshAsset->GetRefSkeleton();
    TArray<FTransform> Rest=Ref.GetRefBonePose();
    for(int32 I=0;I<Rest.Num();++I)
        if(Ref.GetParentIndex(I)>=0)Rest[I]*=Rest[Ref.GetParentIndex(I)];
    struct FPart
    {
        FName Bone,End;
        float Radius,Mass;
        float Swing,Secondary,Twist,Offset;
    };
    // Drape, fingers, jewelry and the detached chalice are not hit targets.
    const FPart Parts[]={
        {TEXT("pelvis"),TEXT("spine_01"),17,15,0,0,0,0},
        {TEXT("spine_01"),TEXT("spine_02"),17,9,16,14,12,0},
        {TEXT("spine_02"),TEXT("spine_03"),17,11,18,14,12,0},
        {TEXT("spine_03"),TEXT("neck_01"),17,11,17,13,12,0},
        {TEXT("neck_01"),TEXT("head"),9,2,18,15,14,0},
        {TEXT("head"),TEXT("head"),10,6,27,20,24,0},
        {TEXT("upperarm_l"),TEXT("lowerarm_l"),9,3.6f,70,46,36,27},
        {TEXT("upperarm_r"),TEXT("lowerarm_r"),9,3.6f,70,46,36,27},
        {TEXT("lowerarm_l"),TEXT("hand_l"),8,2.2f,60,11,23,46},
        {TEXT("lowerarm_r"),TEXT("hand_r"),8,2.2f,60,11,23,46},
        {TEXT("hand_l"),TEXT("middle_01_l"),6,1.1f,28,20,22,0},
        {TEXT("hand_r"),TEXT("middle_01_r"),6,1.1f,28,20,22,0},
        {TEXT("thigh_l"),TEXT("calf_l"),11,8,56,25,20,22},
        {TEXT("thigh_r"),TEXT("calf_r"),11,8,56,25,20,22},
        {TEXT("calf_l"),TEXT("foot_l"),8,4,55,7,10,47},
        {TEXT("calf_r"),TEXT("foot_r"),8,4,55,7,10,47},
        {TEXT("foot_l"),TEXT("ball_l"),6,1.8f,25,13,12,0},
        {TEXT("foot_r"),TEXT("ball_r"),6,1.8f,25,13,12,0}
    };
    for(const auto& Part:Parts)
        if(Ref.FindBoneIndex(Part.Bone)<0||Ref.FindBoneIndex(Part.End)<0)return false;
    for(FName Required:{FName(TEXT("root")),FName(TEXT("chalice")),FName(TEXT("spring"))})
        if(Ref.FindBoneIndex(Required)<0)return false;
    auto Pos=[&](FName Key){return Rest[Ref.FindBoneIndex(Key)].GetLocation();};
    const FVector Up=FVector::UpVector;
    const FVector Front=((Pos(TEXT("ball_l"))-Pos(TEXT("foot_l")))+(Pos(TEXT("ball_r"))-Pos(TEXT("foot_r")))).GetSafeNormal2D();
    const FVector Left=(Pos(TEXT("upperarm_l"))-Pos(TEXT("upperarm_r"))).GetSafeNormal2D();
    PA->Modify();PA->SkeletalBodySetups.Reset();PA->ConstraintSetup.Reset();PA->CollisionDisableTable.Reset();
    struct FVolume{FVector Centre,Half;float Radius;};
    TArray<FVolume> Volumes;
    auto Body=[&](FName Key,FVector A,FVector B,float Radius,float Mass,bool bTool=false)
    {
        const FTransform& RefFrame=Rest[Ref.FindBoneIndex(Key)];
        const float Scale=FMath::Max(.01f,float(RefFrame.GetScale3D().GetAbsMax()));
        auto* Setup=NewObject<USkeletalBodySetup>(PA,NAME_None,RF_Transactional);
        Setup->BoneName=Key;Setup->CollisionTraceFlag=CTF_UseSimpleAsComplex;
        Setup->PhysicsType=PhysType_Default;
        Setup->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Setup->DefaultInstance.SetResponseToChannel(ECC_Pawn,ECR_Ignore);
        Setup->DefaultInstance.SetResponseToChannel(ECC_Visibility,bTool?ECR_Ignore:ECR_Block);
        Setup->DefaultInstance.SetMassOverride(Mass);Setup->DefaultInstance.bUseCCD=true;
        Setup->DefaultInstance.SetMaxDepenetrationVelocity(58.f);
        const FVector Dir=(B-A).GetSafeNormal(UE_SMALL_NUMBER,Up);
        const float Length=FMath::Max(1.f,float(FVector::Distance(A,B))-2*Radius);
        const FVector Mid=.5*(A+B);
        FKSphylElem Shape;
        Shape.Center=RefFrame.InverseTransformPosition(Mid);
        Shape.Rotation=FRotationMatrix::MakeFromZ(RefFrame.InverseTransformVectorNoScale(Dir)).Rotator();
        Shape.Length=Length/Scale;Shape.Radius=Radius/Scale;
        if(bTool)Shape.SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
        if(Key==TEXT("root"))
        {
            Shape.SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Setup->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Setup->bConsiderForBounds=false;
        }
        Setup->AggGeom.SphylElems.Add(Shape);
        Setup->InvalidatePhysicsData();Setup->CreatePhysicsMeshes();
        PA->SkeletalBodySetups.Add(Setup);
        Volumes.Add({Mid,Dir*(Length*.5),Radius});
    };
    Body(TEXT("root"),Pos(TEXT("root")),Pos(TEXT("root")),1.f,1.f);
    for(const auto& Part:Parts)
    {
        FVector A=Pos(Part.Bone),B=Pos(Part.End);
        if(Part.Bone==TEXT("head")){A+=Front*2.;B=A+Up*21.;}
        if(Part.Bone==TEXT("spine_03")){A-=Left*11.;B=A+Left*22.;}
        Body(Part.Bone,A,B,Part.Radius,Part.Mass);
    }
    PA->UpdateBodySetupIndexMap();
    for(const auto& Part:Parts)
    {
        const int32 Child=Ref.FindBoneIndex(Part.Bone);
        int32 Parent=Ref.GetParentIndex(Child);
        while(Parent>=0&&PA->FindBodyIndex(Ref.GetBoneName(Parent))==INDEX_NONE)Parent=Ref.GetParentIndex(Parent);
        if(Parent<0)return false;
        const FName ParentName=Ref.GetBoneName(Parent);
        FVector Axis=(Pos(Part.End)-Pos(Part.Bone)).GetSafeNormal(UE_SMALL_NUMBER,Up);
        const FString Name=Part.Bone.ToString();
        FVector Bend=Name.StartsWith(TEXT("calf_"))?-Front:Front;
        if(Name.StartsWith(TEXT("lowerarm_")))Bend=Front+Left*(Name.EndsWith(TEXT("_l"))?-.48:.48);
        if(FMath::Abs(Axis.Dot(Bend))>.95)Bend=Up;
        const FQuat Q=FRotationMatrix::MakeFromXY(Axis,Bend).ToQuat();
        const FQuat P=(Q*FQuat(FVector::ZAxisVector,FMath::DegreesToRadians(Part.Offset))).GetNormalized();
        auto* Joint=NewObject<UPhysicsConstraintTemplate>(PA,NAME_None,RF_Transactional);
        FConstraintInstance& C=Joint->DefaultInstance;
        C.JointName=Part.Bone;C.ConstraintBone1=Part.Bone;C.ConstraintBone2=ParentName;
        C.SetRefFrame(EConstraintFrame::Frame1,FTransform(Q,Pos(Part.Bone)).GetRelativeTransform(Rest[Child]));
        C.SetRefFrame(EConstraintFrame::Frame2,FTransform(P,Pos(Part.Bone)).GetRelativeTransform(Rest[Parent]));
        C.SetLinearXLimit(LCM_Locked,0);C.SetLinearYLimit(LCM_Locked,0);C.SetLinearZLimit(LCM_Locked,0);
        C.SetAngularSwing1Limit(Part.Swing>0?ACM_Limited:ACM_Locked,Part.Swing);
        C.SetAngularSwing2Limit(Part.Secondary>0?ACM_Limited:ACM_Locked,Part.Secondary);
        C.SetAngularTwistLimit(Part.Twist>0?ACM_Limited:ACM_Locked,Part.Twist);
        C.SetDisableCollision(true);C.SetProjectionParams(true,.25f,.22f,1.8f,10.f);
        Joint->SetDefaultProfile(C);
        PA->ConstraintSetup.Add(Joint);
        PA->DisableCollision(PA->FindBodyIndex(Part.Bone),PA->FindBodyIndex(ParentName));
    }
    for(int32 I=0;I<Volumes.Num();++I)
    for(int32 J=I+1;J<Volumes.Num();++J)
    {
        const auto& A=Volumes[I];const auto& B=Volumes[J];FVector L,R;
        FMath::SegmentDistToSegmentSafe(A.Centre-A.Half,A.Centre+A.Half,B.Centre-B.Half,B.Centre+B.Half,L,R);
        if(I==0||FVector::Dist(L,R)<A.Radius+B.Radius+2.)PA->DisableCollision(I,J);
    }
    PA->UpdateBoundsBodiesArray();PA->PreviewSkeletalMesh=MeshAsset;
    PA->MarkPackageDirty();MeshAsset->MarkPackageDirty();

    auto* BodyMesh=MeshAsset;
    if(!BodyMesh->GetImportedModel()||!SimulationSource->GetImportedModel())return false;
    if(!BodyMesh->GetMeshClothingAssets().IsEmpty())return BodyMesh->GetMeshClothingAssets().Num()==6;
    const auto& Frames=Rest;
    // Dedicated inset colliders, never the gameplay hit volumes or simulated corpse bodies.
    auto* Collision=NewObject<UPhysicsAsset>(BodyMesh,TEXT("DN_ClothColliders"),RF_Transactional);
    auto Capsule=[&](FName From,FName To,double T0,double T1,double Forward,float R)
    {
        const int32 I=Ref.FindBoneIndex(From), J=Ref.FindBoneIndex(To);
        if(I<0 || J<0)return;
        const FVector A=Frames[I].GetLocation(),B=Frames[J].GetLocation();
        const FVector P=FMath::Lerp(A,B,T0)+Front*Forward;
        const FVector Q=FMath::Lerp(A,B,T1)+Front*Forward;
        USkeletalBodySetup* Shape=nullptr;
        for(USkeletalBodySetup* Existing:Collision->SkeletalBodySetups) if(Existing->BoneName==From) Shape=Existing;
        if(!Shape)
        {
            Shape=NewObject<USkeletalBodySetup>(Collision);
            Shape->BoneName=From;
            Collision->SkeletalBodySetups.Add(Shape);
        }
        FKSphylElem C;
        C.Center=Frames[I].InverseTransformPosition((P+Q)*.5);
        C.Rotation=FRotationMatrix::MakeFromZ(Frames[I].InverseTransformVectorNoScale(Q-P)).Rotator();
        C.Radius=R;C.Length=float((P-Q).Size());
        Shape->AggGeom.SphylElems.Add(C);
    };

    for(const TCHAR* Side:{TEXT("_l"),TEXT("_r")})
    {
        auto N=[Side](const TCHAR* K){return FName(*(FString(K)+Side));};
        Capsule(N(TEXT("thigh")),N(TEXT("calf")),.01,.94,0.,6.1f);
        Capsule(N(TEXT("calf")),N(TEXT("foot")),.06,.95,0.,4.1f);
        Capsule(N(TEXT("upperarm")),N(TEXT("lowerarm")),.10,.96,0.,3.85f);
        Capsule(N(TEXT("lowerarm")),N(TEXT("hand")),.025,.9,0.,3.2f);
        Capsule(N(TEXT("foot")),N(TEXT("ball")),.1,1.,0.,4.1f);
    }
    Capsule(TEXT("spine_01"),TEXT("spine_02"),0.,.9,0.,8.f);
    Capsule(TEXT("spine_02"),TEXT("neck_01"),.24,.94,0.,10.f);
    Capsule(TEXT("neck_01"),TEXT("head"),0.,.91,0.,4.5f);
    Collision->UpdateBodySetupIndexMap();Collision->SetPreviewMesh(BodyMesh,false);
    auto FindSection=[](USkeletalMesh* M,const FString& Key)
    {
        const auto& All=M->GetImportedModel()->LODModels[0].Sections;
        for(int32 I=0;I<All.Num();++I)
        {
            const auto& Mat=M->GetMaterials()[All[I].MaterialIndex];
            if(Mat.ImportedMaterialSlotName.ToString()==Key||Mat.MaterialSlotName.ToString()==Key)return I;
        }
        return int32(INDEX_NONE);
    };
    struct FPanel { const TCHAR* Id;float FromZ,ToZ,Travel; };
    const FPanel Panels[]={{TEXT("Gown"),91,8,7.2f},{TEXT("Surcoat"),97,32,6.4f},
        {TEXT("SleeveL"),104,46,6.1f},{TEXT("SleeveR"),104,46,6.1f},
        {TEXT("Cape"),144,107,3.7f},{TEXT("Veil"),152,97,4.7f}};
    auto* Shared=NewObject<UChaosClothSharedSimConfig>(BodyMesh);
    Shared->SubdivisionCount=2;Shared->IterationCount=5;Shared->MaxIterationCount=7;
    for(const auto& Panel:Panels)
    {
        const int32 Display=FindSection(BodyMesh,FString(TEXT("DN_Panel_"))+Panel.Id);
        const int32 Guide=FindSection(SimulationSource,FString(TEXT("DN_Cage_"))+Panel.Id);
        if(Display<0||Guide<0)return false;
        const FString Name=FString(TEXT("DN_Drape_"))+Panel.Id;
        FSkeletalMeshClothBuildParams Params;
        Params.AssetName=Name+TEXT("_Guide");Params.LodIndex=0;Params.SourceSection=Guide;
        Params.bRemoveFromMesh=false;Params.PhysicsAsset=Collision;
        TStrongObjectPtr<UClothingAssetCommon> Source(Cast<UClothingAssetCommon>(
            NewObject<UClothingAssetFactory>()->CreateFromSkeletalMesh(SimulationSource,Params)));
        if(!Source.IsValid()||Source->LodData.Num()!=1)return false;
        auto* Cloth=NewObject<UDrownedNunClothingAsset>(BodyMesh,FName(*Name),RF_Transactional);
        Cloth->InitializeSimulationFrom(Source.Get());Cloth->PhysicsAsset=Collision;
        auto& LOD=Cloth->LodData[0];LOD.bUseMultipleInfluences=false;LOD.bSmoothTransition=true;
        auto& Physical=LOD.PhysicalMeshData;
        const int32 N=Physical.Vertices.Num();
        FPointWeightMap Distance(N);
        Distance.Name=TEXT("DN_WetTravel");Distance.bEnabled=true;
        Distance.CurrentTarget=uint8(EWeightMapTargetCommon::MaxDistance);
        for(int32 I=0;I<N;++I)
        {
            const float Z=Physical.Vertices[I].Z;
            const float T=FMath::SmoothStep(0.f,1.f,(Panel.FromZ-Z)/(Panel.FromZ-Panel.ToZ));
            Distance[I]=Panel.Travel*T*FMath::Clamp((Z-.6f)/8.f,0.f,1.f);
        }
        LOD.PointWeightMaps.Reset();LOD.PointWeightMaps.Add(MoveTemp(Distance));
        auto* Config=NewObject<UChaosClothConfig>(Cloth);
        Config->Density=.48f;
        Config->bUseLegacyBackstop=false;
        Config->EdgeStiffnessWeighted={.97f,.97f};
        Config->AreaStiffnessWeighted={.93f,.93f};
        Config->bUseBendingElements=true;
        Config->BendingStiffnessWeighted={.056f,.056f};
        Config->BucklingRatio=.45f;Config->BucklingStiffnessWeighted={.026f,.026f};
        Config->TetherStiffness={.98f,.98f};Config->TetherScale={1.014f,1.014f};
        Config->bUseGeodesicDistance=true;
        Config->AnimDriveStiffness={.29f,.29f};Config->AnimDriveDamping={.21f,.21f};
        Config->CollisionThickness=1.4f;Config->FrictionCoefficient=.18f;
        Config->DampingCoefficient=.105f;Config->LocalDampingCoefficient=.33f;
        Config->bUseCCD=true;Config->bUseSelfCollisions=false;Config->bUseSelfCollisionSpheres=false;
        Config->LinearVelocityScale=FVector(.32);Config->AngularVelocityScale=.23f;
        Config->bEnableLinearVelocityClamping=true;Config->MaxLinearVelocity=FVector3f(475.f);
        Config->bEnableAngularVelocityClamping=true;Config->MaxAngularVelocity=95.f;

        Cloth->ClothConfigs.Add(Config->GetClass()->GetFName(),Config);
        Cloth->ClothConfigs.Add(Shared->GetClass()->GetFName(),Shared);
        Cloth->ApplyParameterMasks(true);Cloth->RefreshBoneMapping(BodyMesh);
        Cloth->CalculateReferenceBoneIndex();Cloth->InvalidateAllCachedData();
        {
            FScopedSkeletalMeshPostEditChange Change(BodyMesh);
            BodyMesh->Modify();
            int32 Slot=BodyMesh->GetMeshClothingAssets().Num();
            BodyMesh->AddClothingAsset(Cloth);
            if(!Cloth->BindToSkeletalMesh(BodyMesh,0,Display,0))return false;
            auto& Model=BodyMesh->GetImportedModel()->LODModels[0];
            auto& Sec=Model.Sections[Display];auto& User=Model.UserSectionsData.FindOrAdd(Sec.OriginalDataSectionIndex);
            User.CorrespondClothAssetIndex=Sec.CorrespondClothAssetIndex=Slot;
            User.ClothingData=Sec.ClothingData;User.bDisabled=Sec.bDisabled=false;
            BodyMesh->InvalidateDeriveDataCacheGUID();BodyMesh->MarkPackageDirty();
        }
        FAssetCompilingManager::Get().FinishAllCompilation();
        UE_LOG(LogTemp,Display,TEXT("DN BOUND %s on section %d, %d simulation vertices"),Panel.Id,Display,N);
    }
    return true;
#else
    return false;
#endif
}
