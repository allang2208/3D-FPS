// Isolated inspection commandlet. Never linked into the shared game module.
#include "Engine/SkinnedAssetCommon.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "SkeletalMeshAttributes.h"
#include "UObject/SavePackage.h"
#include "MeshDescription.h"
#ifndef SKELETALMESHEDITOR_API
#define SKELETALMESHEDITOR_API DLLIMPORT
#endif
#ifndef SKELETALMESHEDITOR_NON_ATTRIBUTED_API
#define SKELETALMESHEDITOR_NON_ATTRIBUTED_API DLLIMPORT
#endif
#include "SkeletalMeshEditorSubsystem.h"
#include "Engine/SkeletalMeshLODSettings.h"
#include "local.inl"
#include "materials.inl"
#include "switch.inl"
namespace HandLods
{
struct FVert
{
    FVector3f P,N;
    FVector2f UV;
    int32 ID;
    int32 Joint[12];
    float W[12];
};
static_assert(sizeof(FVert)==132);
struct FD {int32 V; FVector3f D;};
#include "bake.inl"
static bool Read(USkeletalMesh* M,const FString& Dest,bool All)
{
    const auto* R=M->GetResourceForRendering();
    if(!R||R->LODRenderData.IsEmpty())return false;
    FBufferArchive Data;
    auto Int=[&](int32 I){Data<<I;};
    auto Float=[&](float F){Data<<F;};
    auto Name=[&](FString S){Data<<S;};
    auto Write=[&](auto& A){Int(A.Num());if(A.Num())Data.Serialize(A.GetData(),A.Num()*sizeof(A[0]));};
    Int(6302);Name(M->GetPathName());
    auto& Ref=M->GetRefSkeleton();
    Int(Ref.GetNum());for(int32 I=0;I<Ref.GetNum();++I)Name(Ref.GetBoneName(I).ToString());
    Int(R->LODRenderData.Num());
    for(int32 Level=0;Level<R->LODRenderData.Num();++Level)
    {
        const auto& L=R->LODRenderData[Level];
        auto* Info=M->GetLODInfo(Level);if(!Info)return false;
        auto& Settings=Info->ReductionSettings;
        auto* W=L.GetSkinWeightVertexBuffer();
        auto* IB=L.MultiSizeIndexContainer.GetIndexBuffer();
        auto& VB=L.StaticVertexBuffers.StaticMeshVertexBuffer;
        if(!W||!IB||!W->GetNeedsCPUAccess()||W->GetMaxBoneInfluences()>12||VB.GetNumTexCoords()==0)return false;
        Int(Level);Int(L.GetNumVertices());Int(VB.GetNumTexCoords());Int(Info->bHasBeenSimplified);
        Int(Settings.BaseLOD);Int(Settings.bRemapMorphTargets);Int(M->HasMeshDescription(Level));
        Float(Info->ScreenSize.Default);Float(Info->LODHysteresis);
        Float(Settings.NumOfTrianglesPercentage);Float(Info->BuildSettings.MorphThresholdPosition);
        Int(L.RenderSections.Num());
        TArray<int32> Remap;Remap.Init(-1,L.GetNumVertices());
        TArray<FVert> Points;TArray<int32> Indices;
        for(const auto& S:L.RenderSections)
        {
            int32 Slot=S.MaterialIndex;
            if(!M->GetMaterials().IsValidIndex(Slot))return false;
            auto& Mat=M->GetMaterials()[Slot];FString Path=GetPathNameSafe(Mat.MaterialInterface.Get());
            bool Keep=All||Path.Contains(TEXT("/BareSkinV10/"))||Path.Contains(TEXT("/BareSkinV9/"));
            Int(Slot);Int(S.BaseVertexIndex);Int(S.NumVertices);Int(S.NumTriangles);Int(Keep);
            Name(Mat.MaterialSlotName.ToString());Name(Path);
            int32 UVBad=0,PointBad=0,Deg=0,Tiny=0;
            FVector2f Low(FLT_MAX,FLT_MAX),High(-FLT_MAX,-FLT_MAX);
            for(uint32 I=S.BaseVertexIndex;I<S.BaseVertexIndex+S.NumVertices;++I)
            {
                auto UV=VB.GetVertexUV(I,0);
                if(UV.ContainsNaN())++UVBad;
                Low.X=FMath::Min(Low.X,UV.X); Low.Y=FMath::Min(Low.Y,UV.Y);
                High.X=FMath::Max(High.X,UV.X); High.Y=FMath::Max(High.Y,UV.Y);
                auto P=L.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(I);
                if(P.ContainsNaN())++PointBad;
                if(!Keep)continue;
                FVert V{};V.ID=I;V.P=P;V.UV=UV;V.N=FVector3f(VB.VertexTangentZ(I));
                int32 Index=0;float Sum=0;
                for(uint32 J=0;J<W->GetMaxBoneInfluences();++J)
                {
                    uint16 Weight=W->GetBoneWeight(I,J);if(!Weight)continue;
                    int32 B=W->GetBoneIndex(I,J);if(!S.BoneMap.IsValidIndex(B))return false;
                    V.Joint[Index]=S.BoneMap[B];V.W[Index++]=Weight;Sum+=Weight;
                }
                if(Sum<=0)return false;
                for(float& F:V.W)F/=Sum;
                Remap[I]=Points.Add(V);
            }
            for(uint32 I=S.BaseIndex;I<S.BaseIndex+3*S.NumTriangles;I+=3)
            {
                auto A=IB->Get(I),B=IB->Get(I+1),C=IB->Get(I+2);
                if(A>=L.GetNumVertices()||B>=L.GetNumVertices()||C>=L.GetNumVertices())return false;
                if(Keep){Indices.Add(Remap[A]);Indices.Add(Remap[B]);Indices.Add(Remap[C]);}
                const auto U=VB.GetVertexUV(B,0)-VB.GetVertexUV(A,0),V=VB.GetVertexUV(C,0)-VB.GetVertexUV(A,0);
                if(FMath::Abs(U.X*V.Y-U.Y*V.X)<1.e-12f)++Deg;
                if(Keep){
                    const auto& Pos=L.StaticVertexBuffers.PositionVertexBuffer;
                    const auto N=(Pos.VertexPosition(B)-Pos.VertexPosition(A))^(Pos.VertexPosition(C)-Pos.VertexPosition(A));
                    if(N.SizeSquared()<1.e-14f)++Tiny;
                }
            }
            Int(UVBad);Int(PointBad);Int(Deg);Int(Tiny);
            Float(Low.X);Float(Low.Y);Float(High.X);Float(High.Y);
        }
        Write(Points);Write(Indices);
        Int(M->GetMorphTargets().Num());
        for(UMorphTarget* MT:M->GetMorphTargets())
        {
            Name(MT->GetName());TArray<FD> Deltas;
            auto Msg=MT->GetMorphTargetDeltas(Level);
            Int(Msg.Num());
            for(auto& Delta:Msg)
            {
                if(Delta.SourceIdx>=uint32(Remap.Num()))return false;
                int32 Id=Remap[Delta.SourceIdx];
                if(Id>=0)Deltas.Add({Id,Delta.PositionDelta});
            }
            Write(Deltas);
        }
    }
    return FFileHelper::SaveArrayToFile(Data,*Dest);
}
}
int32 UFPSArmMotionAuditCommandlet::Main(const FString& Params)
{
    FString Mode,Root,Out;
    if(!FParse::Value(*Params,TEXT("LodMode="),Mode)||!FParse::Value(*Params,TEXT("LodRoot="),Root)||!FParse::Value(*Params,TEXT("LodOut="),Out))return 9;
    TArray<FString> Rows;
    if(!FFileHelper::LoadFileToStringArray(Rows,*(Root/(Mode+TEXT(".txt"))))||Rows.IsEmpty())return 8;
    if(Mode==TEXT("viewsBlue"))
    {
        if(Rows.Num()!=1)return 26;
        TArray<FString> Tokens;Rows[0].ParseIntoArrayWS(Tokens);
        if(Tokens.Num()!=7||Tokens[0]!=TEXT("f60705e531cd"))return 27;
        const FString PK=Tokens[1];
        auto* Mesh=LoadObject<USkeletalMesh>(nullptr,*(PK+TEXT(".")+FPaths::GetCleanFilename(PK)));
        FAssetCompilingManager::Get().FinishAllCompilation();
        IFileManager::Get().MakeDirectory(*(Out/TEXT("data")),true);
        if(!Mesh||!HandLods::Read(Mesh,Out/TEXT("data")/(Tokens[0]+TEXT(".bin")),true))return 28;
        const int32 Fixed=SwitchViews(Out,Rows,false,false);if(Fixed)return Fixed;
        const int32 Dist=SwitchViews(Out/TEXT("sweep"),Rows,false,true);if(Dist)return Dist;
        Tokens[4]=TEXT("r");Rows[0]=FString::Join(Tokens,TEXT(" "));
        return SwitchViews(Out/TEXT("right"),Rows,false,false);
    }
    if(Mode==TEXT("viewsRepairPit"))
    {
        // Re-read the seven changed packages before taking their fixed and automatic views.
        TArray<FString> Pairs;
        if(!FFileHelper::LoadFileToStringArray(Pairs,*(Root/TEXT("pit.txt")))||Pairs.Num()!=7)return 21;
        IFileManager::Get().MakeDirectory(*(Out/TEXT("data")),true);
        for(const auto& Row:Pairs)
        {
            FString K,PK;
            if(!Row.Split(TEXT(" "),&K,&PK)||K.Len()!=12)return 22;
            auto* Mesh=LoadObject<USkeletalMesh>(nullptr,*(PK+TEXT(".")+FPaths::GetCleanFilename(PK)));
            FAssetCompilingManager::Get().FinishAllCompilation();
            if(!Mesh||!HandLods::Read(Mesh,Out/TEXT("data")/(K+TEXT(".bin")),false))return 23;
        }
        const int32 Status=SwitchViews(Out,Rows,false,false);
        if(Status)return Status;
        return SwitchViews(Out/TEXT("sweep"),Rows,false,true);
    }
    if(Mode.StartsWith(TEXT("views")))return SwitchViews(Out,Rows,Mode.StartsWith(TEXT("viewsRepair")),Mode.StartsWith(TEXT("viewsAuto")));
    IFileManager::Get().MakeDirectory(*(Out/TEXT("data")),true);
    int32 I=0,Fail=0;
    for(auto& Row:Rows)
    {
        FString K,PK;
        if(!Row.Split(TEXT(" "),&K,&PK)||K.Len()!=12||!PK.StartsWith(TEXT("/Game/")))return 7;
        auto* M=LoadObject<USkeletalMesh>(nullptr,*(PK+TEXT(".")+FPaths::GetCleanFilename(PK)));
        FAssetCompilingManager::Get().FinishAllCompilation();
        bool OK=M!=nullptr;
        if(OK&&Mode==TEXT("local"))OK=PreserveLocalLOD(M,K,Root,Out);
        if(OK&&Mode.StartsWith(TEXT("bake")))OK=HandLods::Bake(M,K,Out,Root);
        if(OK)OK=ReconcileMaterials(M,K,Out,Mode.StartsWith(TEXT("resolve")));
        if(OK&&!Mode.StartsWith(TEXT("maps")))OK=HandLods::Read(M,Out/TEXT("data")/(K+TEXT(".bin")),Mode.StartsWith(TEXT("gloves"))||K==TEXT("b637484e22b6")||K==TEXT("f60705e531cd"));
        UE_LOG(LogTemp,Display,TEXT("LOD6 %d/%d %s ok=%d"),++I,Rows.Num(),*K,int32(OK));
        if(!OK)++Fail;
        if(I%6==0)CollectGarbage(RF_NoFlags);
    }
    return Fail?5:0;
}
