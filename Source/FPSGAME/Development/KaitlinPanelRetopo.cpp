#if WITH_EDITOR
#include "CoreMinimal.h"
#include "Engine/SkeletalMesh.h"
#include "AssetCompilingManager.h"
#include "BoneWeights.h"
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#include "SkeletalMeshAttributes.h"
#include "Engine/SkinnedAssetCommon.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "ClothingAsset.h"
#include "ClothLODData.h"
#include "ClothConfigBase.h"
#include "SkeletalMeshTypes.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Materials/MaterialInterface.h"
#include "Serialization/BufferArchive.h"
#include "Serialization/MemoryReader.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "UObject/SavePackage.h"
#include "UObject/StrongObjectPtr.h"

namespace KaitlinPanel
{
struct FGarment
{
    const TCHAR* Key;
    const TCHAR* Source;
};
static const FGarment Garments[]={
    {TEXT("BlueOwner"),TEXT("Wardrobe20261226/KaitlinHem01/SK_Blue_Kaitlin_Owner_Cover46")},
    {TEXT("BlueWorld"),TEXT("Wardrobe20261226/Contact27/Hip02/SK_Blue_Kaitlin_shirt")},
    {TEXT("GuardOwner"),TEXT("PriestessGuardSet20261222/Cuirass/Wear/Kaitlin/SK_PG_Cuirass_Kaitlin_owner")},
    {TEXT("GuardWorld"),TEXT("PriestessGuardSet20261222/Cuirass/Wear/Kaitlin/SK_PG_Cuirass_Kaitlin_world")}
};
static const FString Base=TEXT("/Game/Characters/ModularOutfit20260924/");
FString OriginalGarment(const FString& Key)
{
    for(const auto& Garment:Garments)if(Key==Garment.Key)return Base+Garment.Source;
    return {};
}
static bool Dump(USkeletalMesh* Mesh,const FString& Dir,const FString& Key)
{
    if(!Mesh||Mesh->GetLODNum()!=3||!Mesh->GetImportedModel())return false;
    const auto* Data=Mesh->GetResourceForRendering();
    if(!Data||Data->LODRenderData.Num()!=3)return false;
    UE_LOG(LogTemp,Display,TEXT("PANEL_ASSET %s morph=%d cloth=%d"),*Mesh->GetPathName(),Mesh->GetMorphTargets().Num(),Mesh->GetMeshClothingAssets().Num());
    for(int32 L=0;L<3;++L)
    {
        auto* MD=Mesh->GetMeshDescription(L);
        const auto* Info=Mesh->GetLODInfo(L);
        const auto& R=Data->LODRenderData[L];
        const FString File=Dir/(Key+FString::Printf(TEXT("_%d"),L));
        TArray<uint32> Indices;
        R.MultiSizeIndexContainer.GetIndexBuffer(Indices);
        const auto& Pos=R.StaticVertexBuffers.PositionVertexBuffer;
        const auto& Surf=R.StaticVertexBuffers.StaticMeshVertexBuffer;
        const auto& Color=R.StaticVertexBuffers.ColorVertexBuffer;
        const auto& Skin=R.SkinWeightVertexBuffer;
        if(!Surf.GetTexCoordData()||!Surf.GetTangentData()||!Pos.GetVertexData()||!Skin.GetDataVertexBuffer()->GetWeightData())return false;
        const auto& Settings=Info->BuildSettings;
        UE_LOG(LogTemp,Display,TEXT("PANEL_LOD %s %d tri=%d rv=%u src=%d vi=%d uv=%d generated=%d normal=%d tangent=%d mikk=%d"),
            *Key,L,Indices.Num()/3,uint32(R.GetNumVertices()),MD?MD->Vertices().Num():0,MD?MD->VertexInstances().Num():0,int32(Surf.GetNumTexCoords()),
            int32(Info->bHasBeenSimplified),int32(Settings.bRecomputeNormals),int32(Settings.bRecomputeTangents),int32(Settings.bUseMikkTSpace));
        FBufferArchive Ar;
        auto Put=[&](int32 V){Ar<<V;};
        auto Arr=[&](const auto& Values){Ar.Serialize((void*)&Values,sizeof(Values));};
        Put(1701);Put(R.GetNumVertices());Put(Indices.Num());Put(Surf.GetNumTexCoords());Put(R.RenderSections.Num());
        FString Parts;
        for(const auto& S:R.RenderSections)
        {
            Put(S.MaterialIndex);Put(S.BaseVertexIndex);Put(S.NumVertices);Put(S.BaseIndex);Put(S.NumTriangles);
            Put(S.bDisabled);Put(S.HasClothingData());
            Parts+=FString::Printf(TEXT("%d,%s\n"),S.MaterialIndex,*Mesh->GetMaterials()[S.MaterialIndex].MaterialSlotName.ToString());
        }
        if(!FFileHelper::SaveStringToFile(Parts,*(File+TEXT(".slots")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return false;
        Ar.Serialize(Indices.GetData(),Indices.Num()*4);
        for(const auto& S:R.RenderSections)
        {
            for(uint32 V=S.BaseVertexIndex;V<S.BaseVertexIndex+S.NumVertices;++V)
            {
                Arr(Pos.VertexPosition(V));Arr(Surf.VertexTangentX(V));Arr(Surf.VertexTangentZ(V));
                for(uint32 U=0;U<Surf.GetNumTexCoords();++U)Arr(Surf.GetVertexUV(V,U));
                Arr(Color.GetVertexData()&&Color.GetNumVertices()>V?Color.VertexColor(V):FColor::White);
                const auto W=Skin.GetVertexSkinWeights(V);
                for(int32 I=0;I<12;++I)
                {
                    int32 B=W.InfluenceWeights[I]?int32(S.BoneMap[W.InfluenceBones[I]]):-1;
                    Put(B);Put(W.InfluenceWeights[I]);
                }
            }
        }
        if(!FFileHelper::SaveArrayToFile(Ar,*(File+TEXT(".render"))))return false;
        for(const auto& S:R.RenderSections)if(S.HasClothingData())
        {
            const auto& Map=S.ClothMappingDataLODs[0];
            FBufferArchive Binding;
            for(const auto& M:Map)
            {
                Binding.Serialize((void*)&M.PositionBaryCoordsAndDist,16);
                Binding.Serialize((void*)&M.NormalBaryCoordsAndDist,16);
                Binding.Serialize((void*)&M.TangentBaryCoordsAndDist,16);
                Binding.Serialize((void*)&M.SourceMeshVertIndices,8);
                Binding.Serialize((void*)&M.Weight,4);
            }
            if(!FFileHelper::SaveArrayToFile(Binding,*(File+FString::Printf(TEXT("_%d.bind"),int32(S.MaterialIndex)))))return false;
        }
        static_cast<TArray<uint8>&>(Ar).Reset();Ar.Seek(0);
        if(!MD)continue;
        FSkeletalMeshAttributes A(*MD);
        const auto Positions=A.GetVertexPositions();const auto Tex=A.GetVertexInstanceUVs();
        const auto Norm=A.GetVertexInstanceNormals();const auto Tangent=A.GetVertexInstanceTangents();
        const auto Sign=A.GetVertexInstanceBinormalSigns();const auto Tint=A.GetVertexInstanceColors();
        const auto Skinning=A.GetVertexSkinWeights();
        const auto Names=A.GetPolygonGroupMaterialSlotNames();
        Put(1702);Put(MD->Triangles().Num());Put(Tex.GetNumChannels());
        FString Groups;
        for(auto G:MD->PolygonGroups().GetElementIDs())Groups+=FString::Printf(TEXT("%d,%s\n"),G.GetValue(),*Names[G].ToString());
        if(!FFileHelper::SaveStringToFile(Groups,*(File+TEXT(".groups")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return false;
        for(auto Tri:MD->Triangles().GetElementIDs())
        {
            for(auto I:MD->GetTriangleVertexInstances(Tri))
            {
                const auto V=MD->GetVertexInstanceVertex(I);
                Put(Tri.GetValue());Put(MD->GetTrianglePolygonGroup(Tri).GetValue());Put(I.GetValue());Put(V.GetValue());
                Arr(Positions[V]);Arr(Norm[I]);Arr(Tangent[I]);Arr(Sign[I]);Arr(Tint[I]);
                for(int32 U=0;U<Tex.GetNumChannels();++U)Arr(Tex.Get(I,U));
                uint32 Hash=0;
                for(const auto& W:Skinning.Get(V))
                {
                    const int32 B=W.GetBoneIndex();const float Weight=W.GetWeight();
                    Hash=FCrc::MemCrc32(&B,sizeof(B),Hash);Hash=FCrc::MemCrc32(&Weight,sizeof(Weight),Hash);
                }
                Put(Hash);
            }
        }
        if(!FFileHelper::SaveArrayToFile(Ar,*(File+TEXT(".source"))))return false;
    }
    return true;
}

static FString Dest(const FString& Version,const FString& Key)
{
    return Base+TEXT("Wardrobe20261226/PanelRetopo/")+Version+TEXT("/SK_Panel_")+Key+TEXT("_")+Version;
}

static bool SamePhysics(USkeletalMesh* A,USkeletalMesh* B)
{
    if(A->GetMeshClothingAssets().Num()!=1||B->GetMeshClothingAssets().Num()!=1||
       A->GetSkeleton()!=B->GetSkeleton()||A->GetPhysicsAsset()!=B->GetPhysicsAsset()||
       A->GetMaterials().Num()!=B->GetMaterials().Num()||A->GetRefSkeleton().GetNum()!=B->GetRefSkeleton().GetNum())return false;
    for(int32 I=0;I<A->GetRefSkeleton().GetNum();++I)
        if(A->GetRefSkeleton().GetBoneName(I)!=B->GetRefSkeleton().GetBoneName(I)||
            !A->GetRefSkeleton().GetRefBonePose()[I].Equals(B->GetRefSkeleton().GetRefBonePose()[I],.000001))return false;
    for(int32 I=0;I<A->GetMaterials().Num();++I)
    {
        const auto& X=A->GetMaterials()[I];const auto& Y=B->GetMaterials()[I];
        if(X.MaterialInterface!=Y.MaterialInterface||X.MaterialSlotName!=Y.MaterialSlotName)return false;
    }
    const auto* X=Cast<UClothingAssetCommon>(A->GetMeshClothingAssets()[0]);
    const auto* Y=Cast<UClothingAssetCommon>(B->GetMeshClothingAssets()[0]);
    if(!X||!Y||X==Y||!Y->IsIn(B)||X->LodData.Num()!=1||Y->LodData.Num()!=1||
       X->UsedBoneNames!=Y->UsedBoneNames||X->UsedBoneIndices!=Y->UsedBoneIndices||
       !X->PhysicsAsset||!Y->PhysicsAsset||X->ClothConfigs.Num()!=Y->ClothConfigs.Num())return false;
    for(const auto& Config:X->ClothConfigs)
    {
        const auto* Other=Y->ClothConfigs.Find(Config.Key);
        if(!Other||!Config.Value||!Other->Get()||Config.Value->GetClass()!=Other->Get()->GetClass())return false;
        for(TFieldIterator<FProperty> It(Config.Value->GetClass());It;++It)
            if(!It->HasAnyPropertyFlags(CPF_Transient)&&!It->Identical_InContainer(Config.Value.Get(),Other->Get()))return false;
    }
    const auto& P=X->LodData[0].PhysicalMeshData;
    const auto& Q=Y->LodData[0].PhysicalMeshData;
    if(P.Vertices!=Q.Vertices||P.Indices!=Q.Indices||P.Normals!=Q.Normals||P.BoneData.Num()!=Q.BoneData.Num()||
        P.SelfCollisionVertexSet.Num()!=Q.SelfCollisionVertexSet.Num()||P.WeightMaps.Num()!=Q.WeightMaps.Num())return false;
    for(int32 I=0;I<P.BoneData.Num();++I)
    {
        const auto& A1=P.BoneData[I];const auto& A2=Q.BoneData[I];
        if(A1.NumInfluences!=A2.NumInfluences)return false;
        for(int32 J=0;J<A1.NumInfluences;++J)
            if(A1.BoneIndices[J]!=A2.BoneIndices[J]||A1.BoneWeights[J]!=A2.BoneWeights[J])return false;
    }
    for(const auto& W:P.WeightMaps)
    {
        const auto* Map=Q.WeightMaps.Find(W.Key);
        if(!Map||W.Value.Values!=Map->Values)return false;
    }
    for(int32 V:P.SelfCollisionVertexSet)if(!Q.SelfCollisionVertexSet.Contains(V))return false;
    const auto& Bodies=X->PhysicsAsset->SkeletalBodySetups;
    const auto& Copy=Y->PhysicsAsset->SkeletalBodySetups;
    if(Bodies.Num()!=Copy.Num())return false;
    int32 Shapes=0;
    for(int32 I=0;I<Bodies.Num();++I)
    {
        if(!Bodies[I]||!Copy[I]||Bodies[I]->BoneName!=Copy[I]->BoneName)return false;
        const auto& G=Bodies[I]->AggGeom;
        const auto& H=Copy[I]->AggGeom;
        if(!FKAggregateGeom::StaticStruct()->CompareScriptStruct(&G,&H,0))return false;
        Shapes+=G.GetElementCount();
    }
    UE_LOG(LogTemp,Display,TEXT("PANEL_PHYSICS %s particles=%d triangles=%d self=%d shapes=%d"),*B->GetName(),
        P.Vertices.Num(),P.Indices.Num()/3,P.SelfCollisionVertexSet.Num(),Shapes);
    return true;
}

// An indexed surface rebuild: corners in a continuous material island share
// a tangent frame. Never move a point, rewrite a UV, or transfer a skin weight.
// Alternative input for a mesh authored with per-face recomputation. Start from
// its actual built surface, keeping the approved frame on every protected corner.
// Reindex each section independently; simulation and cloth-bound sections are
// copied without changing their vertex/triangle ordering.
static bool Indexed(USkeletalMesh* Mesh,FMemoryReader& R)
{
    FScopedSkeletalMeshPostEditChange Scope(Mesh,true,true);
    for(int32 L=0;L<3;++L)
    {
        int32 Count;R<<Count;
        if(Count==0)continue;
        auto* Info=Mesh->GetLODInfo(L);
        TUniquePtr<FSkeletalMeshLODModel> Model(FSkeletalMeshLODModel::CreateCopy(&Mesh->GetImportedModel()->LODModels[L]));
        if(!Info||!Model||Count!=int32(Model->NumVertices))return false;
        TArray<int32> Remap;Remap.Init(INDEX_NONE,Count);
        int32 Total=0,Protected=0;
        for(auto& Sec:Model->Sections)
        {
            const int32 Start=Sec.BaseVertexIndex;
            TArray<FSoftSkinVertex> Output;
            if(Sec.SoftVertices.Num()!=int32(Sec.NumVertices))return false;
            for(int32 I=0;I<Sec.SoftVertices.Num();++I)
            {
                int32 First;FVector3f Pos,N,T;R<<First<<Pos<<N<<T;
                auto Value=Sec.SoftVertices[I];
                const int32 Global=Start+I;
                if(!Remap.IsValidIndex(Global)||!Pos.Equals(Value.Position,.00001f))return false;
                if(First>=0)
                {
                    if(First<Start||First>Global||Sec.HasClothingData()||Sec.bDisabled||N.ContainsNaN()||T.ContainsNaN()||
                        FMath::Abs(N.SizeSquared()-1.f)>.002f||FMath::Abs(T.SizeSquared()-1.f)>.002f||
                        FMath::Abs(T.Dot(N))>.001f)return false;
                    const float Handed=FVector3f::DotProduct(FVector3f::CrossProduct(Value.TangentX,Value.TangentY),FVector3f(Value.TangentZ))<0?-1.f:1.f;
                    Value.TangentX=T;Value.TangentY=N.Cross(T)*Handed;Value.TangentZ=FVector4f(N,Handed);
                    if(First!=Global)
                    {
                        const auto& Old=Sec.SoftVertices[First-Start];
                        if(Remap[First]<Total||Old.Position!=Value.Position)return false;
                        // Even with matching GPU attributes, leave a separate vertex
                        // wherever the authoring data has extra precision.
                        bool Same=Old.Color==Value.Color&&
                            !FMemory::Memcmp(Old.InfluenceBones,Value.InfluenceBones,sizeof(Value.InfluenceBones))&&
                            !FMemory::Memcmp(Old.InfluenceWeights,Value.InfluenceWeights,sizeof(Value.InfluenceWeights));
                        for(uint32 U=0;U<Model->NumTexCoords;++U)
                            Same&=Old.UVs[U]==Value.UVs[U];
                        if(Same){Remap[Global]=Remap[First];continue;}
                        Value=Sec.SoftVertices[I];
                        ++Protected;
                    }
                }
                Remap[Global]=Total+Output.Add(Value);
            }
            Sec.OverlappingVertices.Reset();
            Sec.BaseVertexIndex=Total;Sec.NumVertices=Output.Num();Total+=Output.Num();
            Sec.SoftVertices=MoveTemp(Output);
        }
        for(auto& Id:Model->IndexBuffer)
        {
            if(!Remap.IsValidIndex(Id)||Remap[Id]<0)return false;
            Id=uint32(Remap[Id]);
        }
        Model->NumVertices=Total;
        Model->MeshToImportVertexMap.SetNum(Total);
        Model->GetRawPointIndices().SetNum(Total);
        for(int32 I=0;I<Total;++I){Model->MeshToImportVertexMap[I]=I;Model->GetRawPointIndices()[I]=I;}
        Model->MaxImportVertex=Total-1;
        FMeshDescription Description;
        Model->GetMeshDescription(Mesh,L,Description);
        Info->bHasBeenSimplified=false;
        Info->ReductionSettings.BaseLOD=L;
        Info->ReductionSettings.NumOfTrianglesPercentage=1.f;
        Info->ReductionSettings.NumOfVertPercentage=1.f;
        Info->ReductionSettings.MaxDeviationPercentage=0.f;
        Info->BuildSettings.bRecomputeNormals=false;
        Info->BuildSettings.bRecomputeTangents=false;
        Info->BuildSettings.bRemoveDegenerates=false;
        if(!Mesh->CreateMeshDescription(L,MoveTemp(Description))||!Mesh->CommitMeshDescription(L))return false;
        UE_LOG(LogTemp,Display,TEXT("PANEL_INDEXED %s lod=%d old=%d new=%d protected=%d"),*Mesh->GetName(),L,Count,Total,Protected);
    }
    return !R.IsError()&&R.Tell()==R.TotalSize();
}

static bool Rebuild(USkeletalMesh* Copy,const FString& Patch)
{
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*Patch)||Copy->GetMorphTargets().Num()||Copy->GetLODNum()!=3)return false;
    FMemoryReader R(Bytes);
    int32 Mark=0;R<<Mark;
    if(Mark==291208)return Indexed(Copy,R);
    if(Mark!=291207)return false;
    FScopedSkeletalMeshPostEditChange Scope(Copy,true,true);
    for(int32 L=0;L<3;++L)
    {
        int32 Rows=0;R<<Rows;
        if(!Rows)continue;
        auto* MD=Copy->GetMeshDescription(L);
        if(!MD||Rows<0||Rows>MD->VertexInstances().Num()||Copy->GetLODInfo(L)->bHasBeenSimplified)return false;
        Copy->ModifyMeshDescription(L);
        FSkeletalMeshAttributes A(*MD);
        auto Z=A.GetVertexInstanceNormals();auto X=A.GetVertexInstanceTangents();
        const auto P=A.GetVertexPositions();
        for(int32 I=0;I<Rows;++I)
        {
            int32 Point,Instance;
            FVector3f Expected,N,T;
            R<<Point<<Instance<<Expected<<N<<T;
            const FVertexInstanceID VI(Instance);
            if(!MD->IsVertexInstanceValid(VI)||MD->GetVertexInstanceVertex(VI).GetValue()!=Point||
                !Expected.Equals(P[FVertexID(Point)],.00001f)||N.ContainsNaN()||T.ContainsNaN()||
                FMath::Abs(N.SizeSquared()-1.f)>.002f||FMath::Abs(T.SizeSquared()-1.f)>.002f||
                FMath::Abs(T.Dot(N))>.001f)return false;
            Z[VI]=N;X[VI]=T;
        }
        auto& Settings=Copy->GetLODInfo(L)->BuildSettings;
        Settings.bRecomputeNormals=false;Settings.bRecomputeTangents=false;
        if(!Copy->CommitMeshDescription(L))return false;
        UE_LOG(LogTemp,Display,TEXT("PANEL_PATCH %s lod=%d wedges=%d"),*Copy->GetName(),L,Rows);
    }
    return !R.IsError()&&R.Tell()==Bytes.Num();
}
static int32 Produce(USkeletalMesh* Mesh,const FString& Dir,const FString& Key,const FString& Version,bool Save)
{
    const FString Package=Dest(Version,Key);
    const FString File=FPackageName::LongPackageNameToFilename(Package,FPackageName::GetAssetPackageExtension());
    if(FPackageName::DoesPackageExist(Package)||IFileManager::Get().FileExists(*File))return 110;
    UPackage* Pkg=CreatePackage(*Package);
    Pkg->FullyLoad();
    TStrongObjectPtr<USkeletalMesh> Copy(DuplicateObject<USkeletalMesh>(Mesh,Pkg,FName(*FPackageName::GetShortName(Package))));
    if(!Copy.IsValid())return 111;
    Copy->SetFlags(RF_Public|RF_Standalone);
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!Rebuild(Copy.Get(),Dir/(Key+TEXT(".patch"))))return 112;
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!Dump(Copy.Get(),Dir,Key+TEXT("_built")))return 113;
    if(!SamePhysics(Mesh,Copy.Get()))return 114;
    if(!Save)return 0;
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(File),true);
    FSavePackageArgs Args;
    Args.TopLevelFlags=RF_Public|RF_Standalone;
    Args.SaveFlags=SAVE_NoError;
    if(!UPackage::SavePackage(Pkg,Copy.Get(),*File,Args))return 115;
    UE_LOG(LogTemp,Display,TEXT("PANEL_SAVED %s"),*Package);
    return 0;
}

int32 Run(const FString& Mode,const FString& Params)
{
    FString Batch;
    if(!FParse::Value(*Params,TEXT("PanelBatch="),Batch)||Batch.IsEmpty()||Batch!=FPaths::MakeValidFileName(Batch)||Batch.Contains(TEXT("..")))return 100;
    const FString Dir=FPaths::ProjectDir()/TEXT("Work/KaitlinPanelRetopo")/Batch;
    IFileManager::Get().MakeDirectory(*Dir,true);
    FString Version,Only;
    FParse::Value(*Params,TEXT("PanelKey="),Only);
    if(Mode!=TEXT("Inspect")&&(!FParse::Value(*Params,TEXT("PanelVersion="),Version)||Version.IsEmpty()||
        !Version.StartsWith(TEXT("R"))||!Version.Mid(1).IsNumeric()||Version.Contains(TEXT("."))))return 104;
    for(const auto& Spec:Garments)
    {
        if(!Only.IsEmpty()&&Only!=Spec.Key)continue;
        const FString Source=Base+Spec.Source;
        TStrongObjectPtr<USkeletalMesh> Mesh(LoadObject<USkeletalMesh>(nullptr,*Source));
        FAssetCompilingManager::Get().FinishAllCompilation();
        if(!Mesh.IsValid())return 101;
        if(Mode==TEXT("Inspect")){if(!Dump(Mesh.Get(),Dir,Spec.Key))return 102;}
        else if(Mode==TEXT("Build")||Mode==TEXT("Dry"))
        {
            const int32 Result=Produce(Mesh.Get(),Dir,Spec.Key,Version,Mode==TEXT("Build"));
            if(Result)return Result;
        }
        else if(Mode==TEXT("Read"))
        {
            TStrongObjectPtr<USkeletalMesh> Other(LoadObject<USkeletalMesh>(nullptr,*Dest(Version,Spec.Key)));
            FAssetCompilingManager::Get().FinishAllCompilation();
            if(!Other.IsValid()||!Dump(Other.Get(),Dir,FString(Spec.Key)+TEXT("_new")))return 117;
            if(!SamePhysics(Mesh.Get(),Other.Get()))return 118;
        }
        else return 103;
    }
    return 0;
}
}
#endif
