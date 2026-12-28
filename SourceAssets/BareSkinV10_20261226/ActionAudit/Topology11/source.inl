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
#include "UObject/UObjectIterator.h"
#include "UObject/UnrealType.h"
static int32 CheckDefaults(const FString& Params)
{
    int32 Visited=0,Errors=0;
    FString Out;
    if(!FParse::Value(*Params,TEXT("LodOut="),Out))return 8;
    FString Log;
    TFunction<void(UStruct*,const void*,const FString&,int)> Inspect;
    Inspect=[&](UStruct* Type,const void* Base,const FString& Prefix,int Depth)
    {
        if(!Base||Depth>5)return;
        for(TFieldIterator<FProperty> It(Type);It;++It)
        {
            const FProperty* Prop=*It;
            for(int32 Id=0;Id<Prop->ArrayDim;++Id)
            {
                const void* Value=Prop->ContainerPtrToValuePtr<void>(Base,Id);
                if(const FStructProperty* Nested=CastField<FStructProperty>(Prop))
                {
                    Inspect(Nested->Struct,Value,Prefix+TEXT(".")+Prop->GetName(),Depth+1);
                    continue;
                }
                if(!CastField<FObjectProperty>(Prop)&&!CastField<FArrayProperty>(Prop))continue;
                if(Prop->GetSize()<8)continue;
                uint64 Bits=0;
                FMemory::Memcpy(&Bits,Value,8);
                if(!Bits||Bits>0xffffffffull)continue;
                ++Errors;
                Log+=FString::Printf(TEXT("BAD_REF %s.%s %s offset=%d bits=%llx\n"),*Prefix,*Prop->GetName(),*Prop->GetCPPType(),Prop->GetOffset_ForInternal(),Bits);
            }
        }
    };
    for(TObjectIterator<UObject> It(RF_NoFlags);It;++It)
    {
        auto* Obj=*It;
        if(Obj->GetClass()->GetOutermost()->GetName()!=TEXT("/Script/FPSGAME"))continue;
        ++Visited;
        if(Obj->HasAnyFlags(RF_ClassDefaultObject)&&Obj->GetClass()->GetStructureSize()>9000)
            Log+=FString::Printf(TEXT("CDO %s size=%d\n"),*Obj->GetName(),Obj->GetClass()->GetStructureSize());
        Inspect(Obj->GetClass(),Obj,Obj->GetPathName(),0);
    }
    Log+=FString::Printf(TEXT("Objects %d invalid %d\n"),Visited,Errors);
    UE_LOG(LogTemp,Display,TEXT("REFS %d invalid %d"),Visited,Errors);
    if(!FFileHelper::SaveStringToFile(Log,*(Out/TEXT("ref.txt"))))return 9;
    return Errors?28:0;
}
#include "BoneWeights.h"
#include "Serialization/MemoryReader.h"
namespace WeaponTopo {
static int SlotOf(USkeletalMesh* Mesh,FName Slot)
{
    int32 I=Mesh->GetMaterials().IndexOfByPredicate([&](const auto& M){return M.ImportedMaterialSlotName==Slot;});
    if(I<0)I=Mesh->GetMaterials().IndexOfByPredicate([&](const auto& M){return M.MaterialSlotName==Slot;});
    if(I<0||!Mesh->GetMaterials()[I].MaterialInterface||Mesh->GetMaterials()[I].MaterialInterface->GetPathName().Contains(TEXT("/BareSkinV10/")))return -1;
    return I;
}
struct FC { int32 Inst,V,B; FVector3f P,N; FVector2f U; uint32 Other; };
struct FT { int32 T,Slot; FC C[3]; };
static_assert(sizeof(FT)==152);
static bool Source(USkeletalMesh* M,const FString& Stem)
{
    auto* MD=M->GetMeshDescription(0);if(!MD)return false;
    FSkeletalMeshAttributes A(*MD);
    auto N=A.GetVertexInstanceNormals();auto P=A.GetVertexPositions();auto UV=A.GetVertexInstanceUVs();
    auto W=A.GetVertexSkinWeights();auto C=A.GetVertexInstanceColors();auto Sign=A.GetVertexInstanceBinormalSigns();
    auto G=A.GetPolygonGroupMaterialSlotNames();
    TArray<int32> Bones;Bones.Init(-1,MD->Vertices().GetArraySize());
    for(auto V:MD->Vertices().GetElementIDs()){
        for(const auto& I:W.Get(V)) if(I.GetWeight()>.999999f)Bones[V.GetValue()]=I.GetBoneIndex();
    }
    for(FName Name:A.GetMorphTargetNames()){
        auto D=A.GetVertexMorphPositionDelta(Name);
        if(D.IsValid())for(auto V:MD->Vertices().GetElementIDs())if(!D[V].IsNearlyZero(.000001f))Bones[V.GetValue()]=-1;
    }
    for(auto T:MD->Triangles().GetElementIDs())if(SlotOf(M,G[MD->GetTrianglePolygonGroup(T)])<0)
        for(auto VI:MD->GetTriangleVertexInstances(T))Bones[MD->GetVertexInstanceVertex(VI).GetValue()]=-1;
    TArray<FT> Rows;Rows.Reserve(MD->Triangles().Num());
    for(auto T:MD->Triangles().GetElementIDs()){
        int32 Slot=SlotOf(M,G[MD->GetTrianglePolygonGroup(T)]);
        if(Slot<0)continue;
        auto& F=Rows.AddDefaulted_GetRef();F.T=T.GetValue();F.Slot=Slot;
        int32 J=0;
        for(auto VI:MD->GetTriangleVertexInstances(T)){
            FVertexID V=MD->GetVertexInstanceVertex(VI);
            uint32 Extra=C.IsValid()?FCrc::MemCrc32(&C[VI],sizeof(FVector4f)):0;
            if(Sign.IsValid()&&Sign[VI]<0)Extra^=1;
            for(int32 Ch=1;Ch<UV.GetNumChannels();++Ch){FVector2f U=UV.Get(VI,Ch);Extra=FCrc::MemCrc32(&U,sizeof(U),Extra);}
            F.C[J++]={VI.GetValue(),V.GetValue(),Bones[V.GetValue()],P[V],N[VI],UV.Get(VI,0),Extra};
        }
    }
    UE_LOG(LogTemp,Display,TEXT("TOPO source %s V=%d F=%d gun=%d UV=%d"),*M->GetName(),MD->Vertices().Num(),MD->Triangles().Num(),Rows.Num(),UV.GetNumChannels());
    if(UV.GetNumChannels()==4){
        TArray<FVector2f> Extra;
        Extra.Reserve(Rows.Num()*9);
        for(auto& F:Rows)for(auto& K:F.C)for(int32 I=1;I<4;I++)Extra.Add(UV.Get(FVertexInstanceID(K.Inst),I));
        if(!FFileHelper::SaveArrayToFile(MakeArrayView(reinterpret_cast<const uint8*>(Extra.GetData()),Extra.Num()*int32(sizeof(FVector2f))),*(Stem+TEXT(".more"))))return false;
    }
    return FFileHelper::SaveArrayToFile(MakeArrayView(reinterpret_cast<const uint8*>(Rows.GetData()),Rows.Num()*int32(sizeof(FT))),*(Stem+TEXT(".raw")));
}
