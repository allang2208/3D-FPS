#include "AshInventory.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/BodySetup.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "StaticMeshResources.h"
#include "Modules/ModuleManager.h"
#include "MeshDescription.h"
#include "Misc/FileHelper.h"
#include "Serialization/BufferArchive.h"
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl,FPSGAME,"FPSGAME");
FString UAshInventory::Inspect(UObject* Object, USkeletalMesh* Reference)
{
    FString Lods,Materials;
    int32 Nano=0,Collision=0,Diffs=0,Bones=0,Shapes=0;
    auto Add=[&](int32 Tri,int32 V,int32 S,float Size,int32 UV){
        Lods+=FString::Printf(TEXT("%d,%d,%d,%.6f,%d;"),Tri,V,S,Size,UV);
    };
    auto Slot=[&](UMaterialInterface* M){
        Materials+=M?M->GetPathName()+TEXT(",")+UEnum::GetValueAsString(M->GetBlendMode())+TEXT(";"):FString(TEXT("null,none;"));
    };
    if(auto* SK=Cast<USkeletalMesh>(Object))
    {
        Nano=SK->GetNaniteSettings().bEnabled;
        const auto& A=SK->GetRefSkeleton();const auto& B=Reference->GetRefSkeleton();
        Bones=A.GetNum(); Diffs=FMath::Abs(Bones-B.GetNum()); Shapes=SK->GetMorphTargets().Num();
        for(int32 I=0;I<FMath::Min(Bones,B.GetNum());I++)
            if(A.GetBoneName(I)!=B.GetBoneName(I)||A.GetParentIndex(I)!=B.GetParentIndex(I)||
                !A.GetRefBonePose()[I].Equals(B.GetRefBonePose()[I],1.e-5f))++Diffs;
        if(const auto* PA=SK->GetPhysicsAsset())Collision=PA->SkeletalBodySetups.Num();
        int32 I=0;
        for(const auto& L:SK->GetResourceForRendering()->LODRenderData)
        {
            int32 Tri=0;
            for(const auto& Sec:L.RenderSections)Tri+=Sec.NumTriangles;
            Add(Tri,L.GetNumVertices(),L.RenderSections.Num(),SK->GetLODInfo(I++)->ScreenSize.Default,L.StaticVertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords());
        }
        for(const auto& M:SK->GetMaterials())Slot(M.MaterialInterface);
    }
    else if(auto* SM=Cast<UStaticMesh>(Object))
    {
        Nano=SM->GetNaniteSettings().bEnabled;
        if(const auto* B=SM->GetBodySetup())Collision=B->AggGeom.GetElementCount();
        const auto* R=SM->GetRenderData();
        int32 I=0;
        for(const auto& L:R->LODResources)
            Add(L.GetNumTriangles(),L.GetNumVertices(),L.Sections.Num(),R->ScreenSize[I++].Default,L.VertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords());
        for(const auto& M:SM->GetStaticMaterials())Slot(M.MaterialInterface);
    }
    return FString::Printf(TEXT("%d,%d,%d,%d,%d|%s|%s"),Nano,Collision,Bones,Diffs,Shapes,*Lods,*Materials);
}

int32 UAshInventory::Refit(UStaticMesh* Mesh)
{
    if(!Mesh || !IsRunningCommandlet() || !FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()).Contains(TEXT("/ASH12Closeout_20261217/PadStaging/")))return -1;
    const bool Factory=Mesh->GetName()==TEXT("SM_ASH12_CheekRest");
    if(!Factory && Mesh->GetName()!=TEXT("SM_ASH_Pad_OT_RL"))return -2;
    Mesh->Modify();
    auto* Desc=Mesh->GetMeshDescription(0);
    if(!Desc)return -3;
    TSet<FVertexID> Shell;
    for(const auto Face:Desc->Triangles().GetElementIDs())
        if(Desc->GetTrianglePolygonGroup(Face).GetValue()==0)
            for(auto Id:Desc->GetTriangleVertices(Face))Shell.Add(Id);
    auto P=Desc->GetVertexPositions();
    int32 Count=0;
    for(auto Id:Shell)
    {
        auto V=P[Id];
        if(Factory)
        {
            // Only the lining loop at the shoulder, keeping the visible contour untouched.
            if(FMath::Abs(V.X+6.103f)>.005f || FMath::Max(FMath::Abs(V.Y),V.Z+1.3f)>2.18f)continue;
            V.Y*=1.073f;V.Z=(V.Z+1.3f)*1.073f-1.3f;
        }
        else
        {
            if(V.X<3.55f || FMath::Abs(V.Y)>.94f || FMath::Abs(V.Z-2.34361f)>.003f)continue;
            V.Z+=.008f;
        }
        P[Id]=V;++Count;
    }
    if(Count>0){Mesh->CommitMeshDescription(0);Mesh->PostEditChange();Mesh->MarkPackageDirty();}
    return Count;
}

bool UAshInventory::ExportPad(UStaticMesh* Mesh,const FString& Prefix)
{
    if(!Mesh || !IsRunningCommandlet())return false;
    int32 Idx=0;
    for(const auto& L:Mesh->GetRenderData()->LODResources)
    {
        FBufferArchive Bytes;
        const auto IB=L.IndexBuffer.GetArrayView();
        for(const auto& Sec:L.Sections)
        {
            int32 Mat=Sec.MaterialIndex;
            for(uint32 I=0;I<Sec.NumTriangles;++I)
            {
                Bytes<<Mat;
                for(uint32 J=0;J<3;++J)
                {
                    auto P=L.VertexBuffers.PositionVertexBuffer.VertexPosition(IB[Sec.FirstIndex+I*3+J])+FVector3f(-22.4f,-.02f,-6.5f);
                    Bytes<<P.X<<P.Y<<P.Z;
                }
            }
        }
        if(!FFileHelper::SaveArrayToFile(Bytes,*(Prefix+FString::FromInt(Idx++)+TEXT(".bin"))))return false;
    }
    return true;
}
