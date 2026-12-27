#include "GuardPoseLibrary.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Misc/FileHelper.h"
#include "Serialization/BufferArchive.h"
#include "Serialization/MemoryReader.h"
#include "MeshDescription.h"
#include "SkeletalMeshTypes.h"
#include "StaticMeshAttributes.h"
#include "SkeletalMeshAttributes.h"
#include "Engine/SkinnedAssetCommon.h"
#include "ClothingAsset.h"
#include "ClothLODData.h"
#include "PointWeightMap.h"
static bool IsContactAsset(const USkeletalMesh* Mesh)
{
    return IsRunningCommandlet() && Mesh && Mesh->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/Contact27/"));
}

int32 UGuardPoseLibrary::ContactSource(USkeletalMesh* Mesh,const FString& File)
{
    if(!IsRunningCommandlet()||!Mesh||!Mesh->GetImportedModel())return -1;
    FBufferArchive Data;
    auto Put=[&](int32 V){Data<<V;};
    auto V3=[&](FVector3f V){Data<<V.X<<V.Y<<V.Z;};
    Put(Mesh->GetLODNum());
    int32 Bound=0;
    for(int32 L=0;L<Mesh->GetLODNum();++L){
        auto* Model=Mesh->GetMeshDescription(L);
        auto& Level=Mesh->GetImportedModel()->LODModels[L];
        Put(Mesh->GetLODInfo(L)->bHasBeenSimplified?1:0);
        Put(Level.Sections.Num());
        for(auto& S:Level.Sections){
            Put(S.MaterialIndex);Put(S.HasClothingData());Put(S.bDisabled);
            if(S.HasClothingData())++Bound;
        }
        if(!Model){Put(0);continue;}
        FSkeletalMeshAttributes A(*Model);
        auto P=A.GetVertexPositions();auto Tex=A.GetVertexInstanceUVs();auto N=A.GetVertexInstanceNormals();
        auto Slot=A.GetPolygonGroupMaterialSlotNames();
        TMap<FVertexInstanceID,int32> Target;
        for(auto T:Model->Triangles().GetElementIDs()){
            const FName Name=Slot[Model->GetTrianglePolygonGroup(T)];
            int32 Part=Name==TEXT("RobeSkirt")?4:Name==TEXT("RobeSimulationProxy")?9:-1;
            if(Part!=-1)for(auto I:Model->GetTriangleVertexInstances(T))Target.Add(I,Part);
        }
        Put(Target.Num());
        for(auto Entry:Target){
            const auto I=Entry.Key;
            const auto V=Model->GetVertexInstanceVertex(I);
            auto UV=Tex.Get(I,0);
            Put(V.GetValue());Put(I.GetValue());Put(Entry.Value);
            V3(P[V]);V3(N[I]);Data<<UV.X<<UV.Y;
        }
    }
    Put(Mesh->GetMeshClothingAssets().Num());
    for(UClothingAssetBase* Base:Mesh->GetMeshClothingAssets()){
        auto* Cloth=Cast<UClothingAssetCommon>(Base);
        if(!Cloth)return -2;
        Put(Cloth->IsIn(Mesh));Put(Cloth->LodData.Num());
        for(auto& L:Cloth->LodData){
            auto& M=L.PhysicalMeshData;
            Put(M.Vertices.Num());for(auto V:M.Vertices)V3(V);
            Put(M.Indices.Num());for(auto I:M.Indices)Put(I);
            Put(M.Normals.Num());for(auto V:M.Normals)V3(V);
            Put(M.WeightMaps.Num());
            for(auto& Pair:M.WeightMaps){
                Put(Pair.Key);Put(Pair.Value.Values.Num());
                for(float W:Pair.Value.Values)Data<<W;
            }
        }
    }
    if(!FFileHelper::SaveArrayToFile(Data,*File))return -3;
    return Bound;
}
int32 UGuardPoseLibrary::FitDress(USkeletalMesh* Mesh,const FString& File)
{
    if(!IsContactAsset(Mesh)||Mesh->GetMeshClothingAssets().Num()!=1)return -1;
    TArray<uint8> Buffer;
    if(!FFileHelper::LoadFileToArray(Buffer,*File))return -2;
    FMemoryReader R(Buffer);
    auto V3=[&](){FVector3f A;R<<A.X<<A.Y<<A.Z;return A;};
    int32 Layers;R<<Layers;
    if(Layers!=Mesh->GetLODNum())return -3;
    int32 Changes=0;
    FScopedSkeletalMeshPostEditChange Scope(Mesh,true,true);
    for(int32 L=0;L<Layers;++L){
        int32 Count;R<<Count;
        if(Count==0)continue;
        auto* Desc=Mesh->GetMeshDescription(L);
        if(!Desc||Mesh->GetLODInfo(L)->bHasBeenSimplified)return -4;
        Mesh->ModifyMeshDescription(L);
        FSkeletalMeshAttributes A(*Desc);
        auto P=A.GetVertexPositions();auto N=A.GetVertexInstanceNormals();auto X=A.GetVertexInstanceTangents();
        TMap<FVertexID,FVector3f> Positions;
        for(int32 I=0;I<Count;++I){
            int32 Vi,Ii;R<<Vi<<Ii;
            const FVertexID Vert(Vi);const FVertexInstanceID Inst(Ii);
            if(!Desc->IsVertexInstanceValid(Inst)||Desc->GetVertexInstanceVertex(Inst)!=Vert)return -5;
            auto Prev=V3(),Dest=V3(),Z=V3();
            if((P[Vert]-Prev).Size()>.001f||(Dest-Prev).Size()>4.5f||Dest.ContainsNaN()||Z.ContainsNaN()||!Z.Normalize())return -6;
            if(auto* D=Positions.Find(Vert))if((*D-Dest).Size()>.0005f)return -7;
            Positions.Add(Vert,Dest);
            auto T=X[Inst]-Z*Z.Dot(X[Inst]);
            if(!T.Normalize()){FVector3f B;Z.FindBestAxisVectors(T,B);}
            N[Inst]=Z;X[Inst]=T;
        }
        for(auto Pair:Positions)P[Pair.Key]=Pair.Value;
        Changes+=Positions.Num();
        if(!Mesh->CommitMeshDescription(L))return -8;
    }
    int32 Physical;R<<Physical;
    if(Physical){
        auto* Cloth=Cast<UClothingAssetCommon>(Mesh->GetMeshClothingAssets()[0]);
        if(!Cloth||!Cloth->IsIn(Mesh)||Cloth->LodData.Num()!=1)return -9;
        auto& M=Cloth->LodData[0].PhysicalMeshData;
        Cloth->Modify();
        for(int32 I=0;I<Physical;++I){
            int32 ID;R<<ID;auto Prev=V3(),Dest=V3(),Z=V3();
            if(!M.Vertices.IsValidIndex(ID)||!M.Normals.IsValidIndex(ID)||(M.Vertices[ID]-Prev).Size()>.001f||Dest.ContainsNaN()||(Dest-Prev).Size()>4.5f||!Z.Normalize())return -10;
            M.Vertices[ID]=Dest;M.Normals[ID]=Z;
        }
        Cloth->InvalidateAllCachedData();
    }
    if(R.IsError()||R.Tell()!=Buffer.Num())return -11;
    return Changes;
}
