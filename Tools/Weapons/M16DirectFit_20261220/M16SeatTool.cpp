#include "M16SeatTool.h"
#include "Animation/MorphTarget.h"
#include "AssetCompilingManager.h"
#include "BoneWeights.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "Misc/FileHelper.h"
#include "Modules/ModuleManager.h"
#include "Serialization/MemoryReader.h"
#include "SkeletalMeshAttributes.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, M16SeatTool)

int32 UM16SeatTool::FitFrame(USkeletalMesh* Mesh, UMaterialInterface* Rail)
{
    if (!Mesh || FString(FApp::GetProjectName())!=TEXT("FitFrame")) return -1;
    const bool Factory=Mesh->GetName()==TEXT("SK_M16_Manny");
    if (!Factory && Mesh->GetName()!=TEXT("SK_M16_AstralOrrery_Manny")) return -2;
    FAssetCompilingManager::Get().FinishAllCompilation();
    const FMeshDescription* Source=Mesh->GetMeshDescription(0);
    if (!Source) return -3;
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*(FPaths::ProjectDir()/(Factory?TEXT("rail.src"):TEXT("lower.src")))))return -4;
    FMemoryReader Input(Bytes,true);
    FMeshDescription MD(*Source);
    FSkeletalMeshAttributes Attr(MD);
    TArray<FSkeletalMaterial> Mats=Mesh->GetMaterials();
    int32 Count=0;
    if (Factory)
    {
        int32 NV=0,NT=0;
        Input<<NV<<NT;
        if(NV<3 || NV>100000 || NT<1 || NT>100000 || !Rail || Mats.Num()!=15)return -5;
        TArray<FVector3f> XYZ,Normals;
        TArray<int32> Indices;
        TArray<FVector2f> UV0;
        XYZ.SetNumUninitialized(NV);Normals.SetNumUninitialized(NT*3);
        Indices.SetNumUninitialized(NT*3);UV0.SetNumUninitialized(NT*3);
        Input.Serialize(XYZ.GetData(),XYZ.Num()*sizeof(FVector3f));
        Input.Serialize(Indices.GetData(),Indices.Num()*sizeof(int32));
        Input.Serialize(Normals.GetData(),Normals.Num()*sizeof(FVector3f));
        Input.Serialize(UV0.GetData(),UV0.Num()*sizeof(FVector2f));
        if(Input.IsError())return -6;
        const int32 Bone=Mesh->GetRefSkeleton().FindBoneIndex(TEXT("WPN_root"));
        if(Bone==INDEX_NONE)return -7;
        const UE::AnimationCore::FBoneWeight Weight(static_cast<uint16>(Bone),1.f);
        FSkeletalMaterial Seat;
        Seat.MaterialInterface=Rail;
        Seat.MaterialSlotName=Seat.ImportedMaterialSlotName=TEXT("M_M16_Seat");
        Mats.Add(Seat);
        const FPolygonGroupID Group=MD.CreatePolygonGroup();
        Attr.GetPolygonGroupMaterialSlotNames()[Group]=Seat.MaterialSlotName;
        Attr.UnregisterImportPointIndexAttribute();
        auto Skin=Attr.GetVertexSkinWeights();
        auto P=Attr.GetVertexPositions();
        auto N=Attr.GetVertexInstanceNormals();
        auto T=Attr.GetVertexInstanceTangents();
        auto S=Attr.GetVertexInstanceBinormalSigns();
        auto UV=Attr.GetVertexInstanceUVs();
        auto Col=Attr.GetVertexInstanceColors();
        TArray<FVertexID> Ids;
        for(const FVector3f& Pos:XYZ)
        {
            FVertexID V=MD.CreateVertex();Ids.Add(V);P[V]=Pos;
            Skin.Set(V,MakeArrayView(&Weight,1));
        }
        for(int32 J=0;J<NT;++J)
        {
            FVertexInstanceID Corners[3];
            for(int32 K=0;K<3;++K)
            {
                int32 I=J*3+K;
                if(!Ids.IsValidIndex(Indices[I]))return -8;
                const auto VI=MD.CreateVertexInstance(Ids[Indices[I]]);
                Corners[K]=VI;
                const FVector3f V=Normals[I].GetSafeNormal();
                N[VI]=V;
                T[VI]=FVector3f::CrossProduct(FMath::Abs(V.Z)>.95f?FVector3f::RightVector:FVector3f::UpVector,V).GetSafeNormal();
                S[VI]=1.f;
                if(Col.IsValid())Col[VI]=FVector4f(1,1,1,1);
                for(int32 L=0;L<UV.GetNumChannels();++L)UV.Set(VI,L,UV0[I]);
            }
            MD.CreateTriangle(Group,MakeArrayView(Corners));++Count;
        }
    }
    else
    {
        // Only the seven lower casting islands move. Keep vertex order, skin profiles,
        // section names, morph attributes and the reference skeleton intact.
        int32 Num=0;Input<<Num;
        if(Num<1||Num>5000)return -9;
        TArray<FVector3f> Pairs;
        Pairs.SetNumUninitialized(Num*2);Input.Serialize(Pairs.GetData(),Pairs.Num()*sizeof(FVector3f));
        auto P=Attr.GetVertexPositions();auto N=Attr.GetVertexInstanceNormals();
        TSet<int32> Matched;
        TSet<FVertexID> Changed;
        TMultiMap<FIntVector,int32> Map;
        auto Key=[](const FVector3f& V){return FIntVector(FMath::RoundToInt(V.X*100),FMath::RoundToInt(V.Y*100),FMath::RoundToInt(V.Z*100));};
        for(int32 I=0;I<Num;++I)Map.Add(Key(Pairs[I*2]),I);
        for(const auto ID:MD.Vertices().GetElementIDs())
        {
            TArray<int32> Candidates;
            Map.MultiFind(Key(P[ID]),Candidates);
            bool bUpdate=false;FVector3f To=P[ID];
            for(int32 I:Candidates)
            {
                if(P[ID].Equals(Pairs[I*2],.00005f))
                {
                    To=Pairs[I*2+1];Matched.Add(I);bUpdate=true;
                }
            }
            if(bUpdate){Changed.Add(ID);P[ID]=To;++Count;}
        }
        if (Matched.Num()!=Num)
        {
            UE_LOG(LogTemp,Error,TEXT("Frame control mismatch %d of %d"),Matched.Num(),Num);
            return -10;
        }
        const FSkeletalMeshConstAttributes Original(*Source);
        const auto BaseNormals=Original.GetVertexInstanceNormals();
        for(const FTriangleID Tri:MD.Triangles().GetElementIDs())
        {
            const auto Ids=MD.GetTriangleVertices(Tri);
            if(!Changed.Contains(Ids[0])&&!Changed.Contains(Ids[1])&&!Changed.Contains(Ids[2]))continue;
            const auto Instances=MD.GetTriangleVertexInstances(Tri);
            auto Face=[&](const auto& Positions)
            {
                return FVector3f::CrossProduct(Positions[Ids[1]]-Positions[Ids[0]],Positions[Ids[2]]-Positions[Ids[0]]).GetSafeNormal();
            };
            const FVector3f Old=Face(Source->GetVertexPositions()),New=Face(P);
            if(Old.IsNearlyZero()||New.IsNearlyZero())continue;
            const FQuat4f R=FQuat4f::FindBetweenNormals(Old,New);
            for(const auto VI:Instances)N[VI]=R.RotateVector(BaseNormals[VI]).GetSafeNormal();
        }
    }
    if(Input.IsError()||Input.Tell()!=Input.TotalSize())return -11;
    Mesh->Modify();
    if(Factory)Mesh->SetMaterials(Mats);
    Mesh->CreateMeshDescription(0,MoveTemp(MD));
    USkeletalMesh::FCommitMeshDescriptionParams Params;Params.bForceUpdate=true;
    if(!Mesh->CommitMeshDescription(0,Params))return -12;
    auto& Settings=Mesh->GetLODInfo(0)->BuildSettings;
    Settings.bRecomputeNormals=false;Settings.bRecomputeTangents=true;
    Settings.bUseHighPrecisionTangentBasis=true;Settings.bUseFullPrecisionUVs=true;
    Mesh->InvalidateDeriveDataCacheGUID();Mesh->Build();
    FAssetCompilingManager::Get().FinishAllCompilation();
    Mesh->MarkPackageDirty();
    return Count;
}
