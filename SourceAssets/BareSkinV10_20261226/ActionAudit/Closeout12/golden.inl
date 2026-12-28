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
static int32 AdjustOne(const FString& Out,const FString& Mode,const FString& Key)
{
    const FString Pkg=TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_")+Key;
    auto* M=LoadObject<USkeletalMesh>(nullptr,*(Pkg+TEXT(".")+FPaths::GetCleanFilename(Pkg)));
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!M||M->GetLODNum()!=4||M->GetMorphTargets().Num()!=8||M->GetOutermost()->GetName()!=Pkg)return 10;
    auto Intact=[&](int32 L){
        int32 N=0;
        for(UMorphTarget* Morph:M->GetMorphTargets())
        {
            if(!Morph)return false;
            if(!Morph->GetMorphTargetDeltas(L).IsEmpty())++N;
            else UE_LOG(LogTemp,Display,TEXT("GOLDEN LOD %d missing %s"),L,*Morph->GetName());
        }
        return N==8;
    };
    if(!HandLods::Read(M,Out/(Key+TEXT(".initial")),true))return 11;
    for(int32 L=0;L<3;++L)if(!Intact(L))return 12;
    const auto* Info=M->GetLODInfo(3);
    UE_LOG(LogTemp,Display,TEXT("GOLDEN ratio %.9f threshold %.9f remap %d shared %s"),Info->ReductionSettings.NumOfTrianglesPercentage,
        Info->BuildSettings.MorphThresholdPosition,int32(Info->ReductionSettings.bRemapMorphTargets),*GetPathNameSafe(M->GetLODSettings()));
    if(Mode==TEXT("read"))return Intact(3)?0:13;
    if(Mode!=TEXT("fix")||Intact(3)||!Info->bHasBeenSimplified)return 14;
    const float Ratio=Info->ReductionSettings.NumOfTrianglesPercentage;
    const float MaxRatio=FMath::Min(Ratio*2.6f,M->GetLODInfo(2)->ReductionSettings.NumOfTrianglesPercentage*.97f);
    for(float Factor:{1.70f,1.78f,1.86f,1.94f,2.02f,2.10f,2.18f,2.27f,2.40f,2.5f,2.58f})
    {
        if(Factor>1.f && M->GetLODSettings())
        {
            TArray<FSkeletalMeshLODInfo> Local;
            for(int32 I=0;I<4;I++)Local.Add(*M->GetLODInfo(I));
            M->SetLODSettings(nullptr);
            if(M->GetLODNum()!=4)return 15;
            for(int32 I=0;I<4;I++)*M->GetLODInfo(I)=Local[I];
        }
        auto& L=*M->GetLODInfo(3);
        L.BuildSettings.MorphThresholdPosition=FMath::Min(L.BuildSettings.MorphThresholdPosition,.00001f);
        L.ReductionSettings.bRemapMorphTargets=true;
        if(Factor>1.f)L.ReductionSettings.NumOfTrianglesPercentage=FMath::Min(MaxRatio,Ratio*Factor);
        M->InvalidateDeriveDataCacheGUID();
        M->Build();
        FAssetCompilingManager::Get().FinishAllCompilation();
        UE_LOG(LogTemp,Display,TEXT("GOLDEN attempt %.4f result %.8f"),Factor,M->GetLODInfo(3)->ReductionSettings.NumOfTrianglesPercentage);
        if(M->GetLODNum()!=4)return 16;
        if(Intact(3))break;
    }
    for(int32 L=0;L<4;L++)if(!Intact(L))return 17;
    if(!HandLods::Read(M,Out/(Key+TEXT(".result")),true))return 18;
    FSavePackageArgs Save;Save.TopLevelFlags=RF_Public|RF_Standalone;Save.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(M->GetOutermost(),M,*(Out/(Key+TEXT(".uasset"))),Save)?0:19;
}
int32 UFPSArmMotionAuditCommandlet::Main(const FString& Params)
{
    if(CheckDefaults(Params)!=0)return 28;
    FString Out,Mode;
    if(!FParse::Value(*Params,TEXT("LodMode="),Mode)||!FParse::Value(*Params,TEXT("LodOut="),Out))return 9;
    for(const FString& Key:{FString(TEXT("l")),FString(TEXT("r"))}){
        UE_LOG(LogTemp,Display,TEXT("GOLDEN side %s"),*Key);
        int32 RC=AdjustOne(Out,Mode,Key);
        if(RC)return RC;
        CollectGarbage(RF_NoFlags);
    }
    return 0;
}
