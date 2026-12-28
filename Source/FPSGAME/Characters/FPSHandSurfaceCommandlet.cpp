#include "FPSHandSurfaceCommandlet.h"

#if WITH_EDITOR
#include "Engine/SkeletalMesh.h"
#include "Animation/MorphTarget.h"
#include "AssetCompilingManager.h"
#include "BoneWeights.h"
#include "MeshDescription.h"
#include "SkeletalMeshAttributes.h"
#include "Materials/MaterialInterface.h"
#include "Serialization/BufferArchive.h"
#include "Serialization/MemoryReader.h"
#include "UObject/SavePackage.h"
#include "Misc/FileHelper.h"
#include "Rendering/SkeletalMeshModel.h"

namespace HandSurface
{
    struct FCorner
    {
        int32 Vertex,Instance,Slot;
        FVector3f Normal;
        FVector2f UV;
    };
    static_assert(sizeof(FCorner)==32);
    struct FPoint
    {
        int32 Index;
        FVector3f Position;
        int32 Bones[12];
        float Weights[12];
    };
    static_assert(sizeof(FPoint)==112);
    struct FDelta
    {
        int32 Index;
        FVector3f D;
    };
    static_assert(sizeof(FDelta)==16);

    static FString NewMaterial(const UMaterialInterface* M)
    {
        if(!M)return {};
        const FString Name=M->GetName();
        if(Name==TEXT("MI_Kaitlin_V9")||Name==TEXT("MI_Kaitlin_V10"))return TEXT("MI_Kaitlin_V10");
        if(Name==TEXT("MI_M4SkinV9")||Name==TEXT("MI_BareSkinV9")||Name==TEXT("MI_BareSkinV10"))return TEXT("MI_BareSkinV10");
        return {};
    }

    template<class T> void Dump(FBufferArchive& Ar,TArray<T>& Data)
    {
        int32 Num=Data.Num();Ar<<Num;
        if(Num)Ar.Serialize(Data.GetData(),int64(Num)*sizeof(T));
    }

    // Polygon groups are referenced by imported material name; indices can differ after reimport.
    static bool SkinGroups(const TArray<FSkeletalMaterial>& Mats,FMeshDescription& MD,TMap<FPolygonGroupID,int32>& Slots)
    {
        auto Names=FSkeletalMeshAttributes(MD).GetPolygonGroupMaterialSlotNames();
        for(FPolygonGroupID G:MD.PolygonGroups().GetElementIDs())
        {
            const FName Name=Names[G];
            int32 I=Mats.IndexOfByPredicate([&](const auto& M){return M.ImportedMaterialSlotName==Name;});
            if(I<0)I=Mats.IndexOfByPredicate([&](const auto& M){return M.MaterialSlotName==Name;});
            if(I<0)
            {
                UE_LOG(LogTemp,Warning,TEXT("BARE10 unknown group %s"),*Name.ToString());
                continue;
            }
            if(!NewMaterial(Mats[I].MaterialInterface).IsEmpty())Slots.Add(G,I);
        }
        return Slots.Num()>0;
    }

    static bool Export(USkeletalMesh* Mesh,FMeshDescription& MD,const FString& File)
    {
        FBufferArchive Ar;
        FSkeletalMeshAttributes Attr(MD);
        TMap<FPolygonGroupID,int32> Slots;
        if(!SkinGroups(Mesh->GetMaterials(),MD,Slots))return false;
        auto P=Attr.GetVertexPositions();auto N=Attr.GetVertexInstanceNormals();
        auto UV=Attr.GetVertexInstanceUVs();auto Skin=Attr.GetVertexSkinWeights();
        const auto& Ref=Mesh->GetRefSkeleton();auto Bind=Ref.GetRefBonePose();
        int32 Count=Ref.GetNum();Ar<<Count;
        for(int32 I=0;I<Count;++I)
        {
            FString Name=Ref.GetBoneName(I).ToString();int32 Parent=Ref.GetParentIndex(I);
            if(Parent>=0)Bind[I]*=Bind[Parent];
            FVector Pos=Bind[I].GetTranslation(),Scale=Bind[I].GetScale3D();FQuat Q=Bind[I].GetRotation();
            Ar<<Name<<Parent<<Pos.X<<Pos.Y<<Pos.Z<<Q.X<<Q.Y<<Q.Z<<Q.W<<Scale.X<<Scale.Y<<Scale.Z;
        }
        Count=Mesh->GetLODNum();Ar<<Count;
        for(int32 I=0;I<Count;++I)
        {
            const auto& L=*Mesh->GetLODInfo(I);
            int32 Flag=(Mesh->HasMeshDescription(I)?1:0)|(L.bHasBeenSimplified?2:0)|(L.BuildSettings.bRecomputeNormals?4:0)|(L.BuildSettings.bRecomputeTangents?8:0);
            int32 Tris=0;
            for(const auto& S:Mesh->GetImportedModel()->LODModels[I].Sections)
                if(Mesh->GetMaterials().IsValidIndex(S.MaterialIndex)&&!NewMaterial(Mesh->GetMaterials()[S.MaterialIndex].MaterialInterface).IsEmpty())Tris+=S.NumTriangles;
            Ar<<Flag<<Tris;
        }
        Count=Mesh->GetMaterials().Num();Ar<<Count;
        for(const auto& M:Mesh->GetMaterials())
        {
            FString Name=M.MaterialSlotName.ToString(),Path=GetPathNameSafe(M.MaterialInterface.Get());Ar<<Name<<Path;
        }
        TSet<FVertexID> Seen;TArray<FPoint> Points;TArray<FCorner> Corners;
        uint32 Other=0;
        for(FTriangleID Tri:MD.Triangles().GetElementIDs())
        {
            const int32* Slot=Slots.Find(MD.GetTrianglePolygonGroup(Tri));
            for(FVertexInstanceID VI:MD.GetTriangleVertexInstances(Tri))
            {
                const FVertexID V=MD.GetVertexInstanceVertex(VI);
                if(!Slot)
                {
                    Other=FCrc::MemCrc32(&P[V],sizeof(FVector3f),Other);
                    const FVector2f Tex=UV.Get(VI,0);
                    Other=FCrc::MemCrc32(&Tex,sizeof(Tex),Other);
                    continue;
                }
                Corners.Add({V.GetValue(),VI.GetValue(),*Slot,N[VI],UV.Get(VI,0)});
                if(Seen.Contains(V))continue;
                Seen.Add(V);FPoint Row{};Row.Index=V.GetValue();Row.Position=P[V];int32 K=0;
                for(const auto& W:Skin.Get(V))
                {
                    if(K>=12)return false;
                    Row.Bones[K]=W.GetBoneIndex();Row.Weights[K++]=W.GetWeight();
                }
                Points.Add(Row);
            }
        }
        Ar<<Other;
        Dump(Ar,Points);Dump(Ar,Corners);
        TArray<FName> Targets=Attr.GetMorphTargetNames();Count=Targets.Num();Ar<<Count;
        for(FName Key:Targets)
        {
            FString S=Key.ToString();Ar<<S;
            auto D=Attr.GetVertexMorphPositionDelta(Key);TArray<FDelta> Changed;
            for(const auto& V:Points)
            {
                const FVector3f Val=D[FVertexID(V.Index)];
                if(!Val.IsNearlyZero(1.e-7f))Changed.Add({V.Index,Val});
            }
            Dump(Ar,Changed);
        }
        Count=Mesh->GetMorphTargets().Num();Ar<<Count;
        for(UMorphTarget* Morph:Mesh->GetMorphTargets()){FString Name=Morph->GetName();Ar<<Name;}
        UE_LOG(LogTemp,Display,TEXT("BARE10 %s %d pts %d tris %d shapes"),*Mesh->GetName(),Points.Num(),Corners.Num()/3,Count);
        return !Corners.IsEmpty() && FFileHelper::SaveArrayToFile(Ar,*File);
    }

    // Rebuild only the skin groups when their atlas predates V9. Never append
    // or renumber material slots. All incoming joint indices use this mesh's own reference.
    static bool ReplaceSkin(USkeletalMesh* Mesh,FMeshDescription& MD,const FString& Patch)
    {
        TMap<FPolygonGroupID,int32> Slots;
        if(!SkinGroups(Mesh->GetMaterials(),MD,Slots))return false;
        TSet<FPolygonID> Old;
        for(FPolygonID Id:MD.Polygons().GetElementIDs())
            if(Slots.Contains(MD.GetPolygonPolygonGroup(Id)))Old.Add(Id);
        TArray<uint8> Raw;if(!FFileHelper::LoadFileToArray(Raw,*Patch))return false;
        FMemoryReader Ar(Raw,true);
        int32 Magic=0,NV=0,NT=0,NM=0;Ar<<Magic<<NV<<NT<<NM;
        if(Magic!=101024||NV<5000||NV>24000||(NT!=18543&&NT!=37086)||NM<4||NM>200)return false;
        FSkeletalMeshAttributes A(MD);
        A.UnregisterImportPointIndexAttribute();
        auto P=A.GetVertexPositions();auto N=A.GetVertexInstanceNormals();auto UV=A.GetVertexInstanceUVs();
        auto Tang=A.GetVertexInstanceTangents();auto Signs=A.GetVertexInstanceBinormalSigns();
        auto Col=A.GetVertexInstanceColors();auto Skin=A.GetVertexSkinWeights();
        TArray<FVertexID> Vertices;
        for(int32 I=0;I<NV;++I)
        {
            FPoint Pt;Ar.Serialize(&Pt,sizeof(Pt));
            if(Ar.IsError()||Pt.Position.ContainsNaN())return false;
            FVertexID V=MD.CreateVertex();P[V]=Pt.Position;Vertices.Add(V);
            TArray<UE::AnimationCore::FBoneWeight> Influences;
            for(int32 J=0;J<12;++J)if(Pt.Weights[J]>0)
            {
                if(Pt.Bones[J]<0||Pt.Bones[J]>=Mesh->GetRefSkeleton().GetNum())return false;
                Influences.Emplace(uint16(Pt.Bones[J]),Pt.Weights[J]);
            }
            if(Influences.IsEmpty())return false;
            Skin.Set(V,MakeArrayView(Influences));
        }
        for(int32 I=0;I<NT;++I)
        {
            int32 Mat=0;Ar<<Mat;
            const FPolygonGroupID* Group=Slots.FindKey(Mat);if(!Group)return false;
            FVertexInstanceID Tri[3];
            for(int32 J=0;J<3;++J)
            {
                int32 Index=0;FVector3f Normal,Tangent;float Sign;Ar<<Index;
                Ar<<Normal.X<<Normal.Y<<Normal.Z<<Tangent.X<<Tangent.Y<<Tangent.Z<<Sign;
                if(Ar.IsError()||!Vertices.IsValidIndex(Index)||!Normal.IsNormalized()||!Tangent.IsNormalized())return false;
                const FVertexInstanceID VI=MD.CreateVertexInstance(Vertices[Index]);Tri[J]=VI;
                N[VI]=Normal;Tang[VI]=Tangent;Signs[VI]=Sign;
                if(Col.IsValid())Col[VI]=FVector4f(1,1,1,1);
                for(int32 H=0;H<4;++H)
                {
                    FVector2f Value;Ar<<Value.X<<Value.Y;
                    if(H<UV.GetNumChannels())UV.Set(VI,H,Value);
                }
            }
            MD.CreateTriangle(*Group,MakeArrayView(Tri));
        }
        for(int32 I=0;I<NM;++I)
        {
            int32 Len=0,K=0;Ar<<Len;
            if(Len<=0||Len>=128)return false;
            ANSICHAR Buf[128]={};Ar.Serialize(Buf,Len);Ar<<K;
            FString Name=ANSI_TO_TCHAR(Buf);
            if(Ar.IsError()||K<1||K>NV||!Name.StartsWith(TEXT("JC_")))return false;
            FName Key(*Name);
            if(!A.GetMorphTargetNames().Contains(Key)&&!A.RegisterMorphTargetAttribute(Key,false))return false;
            auto Delta=A.GetVertexMorphPositionDelta(Key);
            for(int32 J=0;J<K;++J)
            {
                FDelta Change;Ar.Serialize(&Change,sizeof(Change));
                if(Ar.IsError()||!Vertices.IsValidIndex(Change.Index)||Change.D.ContainsNaN())return false;
                Delta[Vertices[Change.Index]]=Change.D;
            }
        }
        if(Ar.IsError()||Ar.Tell()!=Ar.TotalSize())return false;
        MD.DeletePolygons(Old.Array());
        FElementIDRemappings Remap;MD.Compact(Remap);
        return true;
    }

    static bool Apply(USkeletalMesh* Mesh,FMeshDescription& MD,const FString& Patch)
    {
        TArray<uint8> Bytes;if(!FFileHelper::LoadFileToArray(Bytes,*Patch))return false;
        FMemoryReader Ar(Bytes,true);
        FSkeletalMeshAttributes A(MD);
        TMap<FPolygonGroupID,int32> Slots;
        if(!SkinGroups(Mesh->GetMaterials(),MD,Slots))return false;
        TSet<FVertexID> Verts;TSet<FVertexInstanceID> Corners;
        for(FTriangleID Tri:MD.Triangles().GetElementIDs())
            if(Slots.Contains(MD.GetTrianglePolygonGroup(Tri)))
                for(FVertexInstanceID VI:MD.GetTriangleVertexInstances(Tri))
                {
                    Corners.Add(VI);Verts.Add(MD.GetVertexInstanceVertex(VI));
                }
        int32 Magic=0,NV=0,NC=0,NM=0;Ar<<Magic<<NV<<NC<<NM;
        if(Magic!=101023||NV!=Verts.Num()||NC!=Corners.Num()||NM<0||NM>160)return false;
        auto P=A.GetVertexPositions();auto UV=A.GetVertexInstanceUVs();
        auto N=A.GetVertexInstanceNormals();auto T=A.GetVertexInstanceTangents();
        auto S=A.GetVertexInstanceBinormalSigns();
        for(int32 I=0;I<NV;++I)
        {
            FDelta V;Ar.Serialize(&V,sizeof(V));FVertexID Id(V.Index);
            if(Ar.IsError()||!Verts.Contains(Id)||V.D.ContainsNaN()||FVector3f::Dist(P[Id],V.D)>0.65f)return false;
            P[Id]=V.D;
        }
        for(int32 I=0;I<NC;++I)
        {
            int32 Index=0;FVector3f Normal,Tangent;FVector2f Tex;float Sign=0;
            Ar<<Index<<Normal.X<<Normal.Y<<Normal.Z<<Tex.X<<Tex.Y<<Tangent.X<<Tangent.Y<<Tangent.Z<<Sign;
            FVertexInstanceID Id(Index);
            if(Ar.IsError()||!Corners.Contains(Id)||Normal.ContainsNaN()||Tangent.ContainsNaN()||Tex.ContainsNaN()
                || !Normal.IsNormalized() || !Tangent.IsNormalized() || FMath::Abs(Sign)!=1.f)return false;
            N[Id]=Normal;UV.Set(Id,0,Tex);T[Id]=Tangent;S[Id]=Sign;
        }
        for(int32 I=0;I<NM;++I)
        {
            int32 Len=0,K=0;Ar<<Len;
            if(Len<=0||Len>=96)return false;
            ANSICHAR Buf[96]={};Ar.Serialize(Buf,Len);Ar<<K;
            FString Name=ANSI_TO_TCHAR(Buf);
            if(Ar.IsError()||K<1||K>NV||(!Name.StartsWith(TEXT("JC_Wrist"))&&!Name.StartsWith(TEXT("JC_Elbow"))&&!Name.StartsWith(TEXT("JC_Pose_"))))return false;
            FName Key(*Name);
            if(!A.GetMorphTargetNames().Contains(Key)&&!A.RegisterMorphTargetAttribute(Key,false))return false;
            auto Delta=A.GetVertexMorphPositionDelta(Key);
            auto Normals=A.GetVertexInstanceMorphNormalDelta(Key);
            for(FVertexID V:Verts)Delta[V]=FVector3f::ZeroVector;
            if(Normals.IsValid())for(FVertexInstanceID VI:Corners)Normals[VI]=FVector3f::ZeroVector;
            for(int32 J=0;J<K;++J)
            {
                FDelta Change;Ar.Serialize(&Change,sizeof(Change));FVertexID V(Change.Index);
                if(Ar.IsError()||!Verts.Contains(V)||Change.D.ContainsNaN()||Change.D.Size()>1.3f)return false;
                Delta[V]=Change.D;
            }
        }
        return !Ar.IsError()&&Ar.Tell()==Ar.TotalSize();
    }

    static bool Process(const FString& Root,const FString& Phase,const FString& Key,const FString& PK)
    {
        const FString ObjectPath=PK+TEXT(".")+FPaths::GetCleanFilename(PK);
        USkeletalMesh* Mesh=LoadObject<USkeletalMesh>(nullptr,*ObjectPath);
        if(!Mesh)return false;
        FAssetCompilingManager::Get().FinishAllCompilation();
        const bool Stage=Phase==TEXT("stage");
        TArray<FName> Original;
        for(UMorphTarget* M:Mesh->GetMorphTargets())Original.Add(M->GetFName());
        int32 LODs=Mesh->GetLODNum();
        TArray<FString> ActionRows;
        if(Stage)FFileHelper::LoadFileToStringArray(ActionRows,*(Root/TEXT("actions.txt")));
        const bool bActions=ActionRows.Contains(Key+TEXT(" ")+PK);
        for(int32 L=0;L<LODs;++L)
        {
            if(L>0&&(!Mesh->HasMeshDescription(L)||Mesh->GetLODInfo(L)->bHasBeenSimplified))continue;
            auto* Source=Mesh->GetMeshDescription(L);if(!Source)return false;
            FMeshDescription MD(*Source);
            FString Stem=Key+FString::Printf(TEXT("_%d.bin"),L);
            if(!Stage)
            {
                if(!Export(Mesh,MD,Root/Phase/Stem))return false;
                continue;
            }
            const FString Swap=Root/TEXT("swap")/Stem;
            if(FPaths::FileExists(Swap))
            {
                if(!ReplaceSkin(Mesh,MD,Swap))return false;
            }
            else if(!Apply(Mesh,MD,Root/TEXT("patch")/Stem))return false;
            // Preserve small pose-dependent wrinkle and wrist corrections. The default
            // 0.015 cm threshold drops entire low-amplitude shapes on these carriers.
            if(bActions)
                Mesh->GetLODInfo(L)->BuildSettings.MorphThresholdPosition=.00001f;
            Mesh->CreateMeshDescription(L,MoveTemp(MD));
            USkeletalMesh::FCommitMeshDescriptionParams Params;Params.bForceUpdate=true;
            if(!Mesh->CommitMeshDescription(L,Params))return false;
        }
        if(!Stage)return true;
        auto Mats=Mesh->GetMaterials();
        for(auto& M:Mats)
        {
            const FString New=NewMaterial(M.MaterialInterface.Get());if(New.IsEmpty())continue;
            const FString Path=TEXT("/Game/Characters/ModularOutfit20260924/BareSkinV10/")+New+TEXT(".")+New;
            M.MaterialInterface=LoadObject<UMaterialInterface>(nullptr,*Path);
            if(!M.MaterialInterface)return false;
        }
        Mesh->SetMaterials(Mats);Mesh->InvalidateDeriveDataCacheGUID();Mesh->Build();
        FAssetCompilingManager::Get().FinishAllCompilation();
        if(Mesh->GetLODNum()!=LODs)return false;
        for(FName Name:Original)if(!Mesh->FindMorphTarget(Name))
        {
            UE_LOG(LogTemp,Error,TEXT("BARE10 lost shape %s"),*Name.ToString());return false;
        }
        FMeshDescription Result(*Mesh->GetMeshDescription(0));
        if(!Export(Mesh,Result,Root/Phase/(Key+TEXT("_0.bin"))))return false;
        FSavePackageArgs Save;Save.TopLevelFlags=RF_Public|RF_Standalone;Save.SaveFlags=SAVE_NoError;
        return UPackage::SavePackage(Mesh->GetOutermost(),Mesh,*(Root/Phase/(Key+TEXT(".uasset"))),Save);
    }
}
#endif

int32 UFPSHandSurfaceCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    FString Phase,Group;
    if(!FParse::Value(*Params,TEXT("Phase="),Phase)||!FParse::Value(*Params,TEXT("Group="),Group)
        ||(Phase!=TEXT("export")&&Phase!=TEXT("stage")&&Phase!=TEXT("check")))return 2;
    const FString Root=FPaths::ProjectDir()/TEXT("Work/BareSkinV10_20261226");
    TArray<FString> Lines;
    if(!FFileHelper::LoadFileToStringArray(Lines,*(Root/(Group+TEXT(".txt"))))||Lines.IsEmpty())return 3;
    IFileManager::Get().MakeDirectory(*(Root/Phase),true);
    int32 Count=0,Failures=0;
    for(const FString& Line:Lines)
    {
        FString Key,PK;
        if(!Line.Split(TEXT(" "),&Key,&PK)||!PK.StartsWith(TEXT("/Game/"))||Key.Len()!=12||Key.Contains(TEXT("/"))||Key.Contains(TEXT("\\")))return 4;
        if(!HandSurface::Process(Root,Phase,Key,PK))
        {
            UE_LOG(LogTemp,Error,TEXT("BARE10 failed %s %s"),*Phase,*PK);++Failures;
        }
        else UE_LOG(LogTemp,Display,TEXT("BARE10 done %s %s"),*Phase,*PK);
        if(++Count%5==0)CollectGarbage(RF_NoFlags);
    }
    return Failures?5:0;
#else
    return 1;
#endif
}
