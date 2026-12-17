#include "ASH12EclipseAssetTools.h"
#include "Engine/SkeletalMesh.h"

#if WITH_EDITOR
#include "Animation/MorphTarget.h"
#include "AssetCompilingManager.h"
#include "BoneWeights.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "SkeletalMeshAttributes.h"
#include "Serialization/MemoryReader.h"
#include "Misc/FileHelper.h"
#include "ASH12Eclipse.h"

namespace EclipseAuthoring
{
    struct FCorner
    {
        int32 Point;
        FVector3f Normal;
        FVector2f UV;
    };
    static_assert(sizeof(FCorner)==24);
    FName ReadName(FArchive& Stream)
    {
        int32 Size=0;
        Stream << Size;
        if(Size<=0 || Size>120 || Stream.IsError()) { Stream.SetError();return NAME_None; }
        ANSICHAR Name[121]={};
        Stream.Serialize(Name,Size);
        return FName(ANSI_TO_TCHAR(Name));
    }
    FTransform Pose(const FReferenceSkeleton& Ref,FName Name)
    {
        FTransform Result=FTransform::Identity;
        for(int32 Bone=Ref.FindBoneIndex(Name);Bone!=INDEX_NONE;Bone=Ref.GetParentIndex(Bone))
            Result*=Ref.GetRefBonePose()[Bone];
        return Result;
    }
    template<typename T>
    bool ReadArray(FArchive& Stream,TArray<T>& Data,int32 Count)
    {
        if(Count<0 || Count>5000000 || Stream.IsError() || Stream.TotalSize()-Stream.Tell()<int64(sizeof(T))*Count)return false;
        Data.SetNumUninitialized(Count);Stream.Serialize(Data.GetData(),int64(Count)*sizeof(T));
        return !Stream.IsError();
    }
}
#endif

bool UASH12EclipseAssetTools::PopulateEclipseMesh(USkeletalMesh* Mesh)
{
#if WITH_EDITOR
    using namespace EclipseAuthoring;
    if(!Mesh)return false;
    const bool Rose=Mesh->GetPathName()==ASH12Eclipse::RosePath;
    if(!Rose && Mesh->GetPathName()!=ASH12Eclipse::MeshPath)return false;
    FAssetCompilingManager::Get().FinishAllCompilation();
    USkeletalMesh* Factory=LoadObject<USkeletalMesh>(nullptr,ASH12Eclipse::FactoryMeshPath);
    if(!Factory || Mesh->GetSkeleton()!=Factory->GetSkeleton())return false;
    const FMeshDescription* Source=Factory->GetMeshDescription(0);
    if(!Source || Factory->GetMaterials().Num()!=9)return false;
    TArray<uint8> Blob;
    // Motion includes the approved R3 body and a right-side part skinned to its native track.
    const FString Motion=FPaths::ProjectDir()/TEXT("Work/ASH12EclipseX_Motion_20261215/EclipseMotion.bin");
    const FString Base=FPaths::ProjectDir()/TEXT("Work/ASH12EclipseX_UE_20261215/EclipseR3.bin");
    const FString Fit=FPaths::ProjectDir()/TEXT("Work/ASH12EclipseX_Fit_20261215/EclipseFit.bin");
    const FString Signal=FPaths::ProjectDir()/TEXT("Work/ASH12EclipseX_Signal_20261215/EclipseSignal.bin");
    const FString RoseLine=FPaths::ProjectDir()/TEXT("Work/ASH12RoseLine_UE_20261215/RoseLineR3.bin");
    const FString& Input=Rose?RoseLine:(FPaths::FileExists(Signal)?Signal:(FPaths::FileExists(Fit)?Fit:(FPaths::FileExists(Motion)?Motion:Base)));
    if(!FFileHelper::LoadFileToArray(Blob,*Input))return false;
    FMemoryReader Stream(Blob,true);
    uint32 Magic=0;int32 Count=0;Stream<<Magic<<Count;
    if(Magic!=(Rose?0x33524C52u:0x33525845u) || Count<1 || Count>128)return false;
    // Preserve the actual arm polygons, skin profiles, ref skeleton, UVs and morphs.
    // Append to a local copy before replacing the seven non-arm polygon groups.
    FMeshDescription MD(*Source);
    FSkeletalMeshAttributes Attr(MD);
    Attr.UnregisterImportPointIndexAttribute();
    const FReferenceSkeleton& Ref=Factory->GetRefSkeleton();
    const FTransform Rear=Pose(Ref,TEXT("WPN_RearSight"));
    const FTransform Front=Pose(Ref,TEXT("WPN_FrontSight"));
    const FQuat Rotation=FRotationMatrix::MakeFromXZ(Front.GetLocation()-Rear.GetLocation(),Rear.GetRotation().GetAxisZ()).ToQuat();
    const FTransform ArtToMesh(Rotation,Rear.GetLocation());
    TArray<FSkeletalMaterial> Mats=Factory->GetMaterials();
    const TCHAR* Extras[]={TEXT("EX_Pad"),TEXT("EX_Spur"),TEXT("EX_SideL"),TEXT("EX_SideR"),TEXT("EX_Letter")};
    const TCHAR* RoseExtras[]={TEXT("RL_CheekPad"),TEXT("RL_FactoryStock"),TEXT("RL_SideL"),TEXT("RL_SideR"),
        TEXT("RL_Letter"),TEXT("RL_NoseInk"),TEXT("RL_StockInk"),TEXT("RL_Resin"),TEXT("RL_Obsidian"),TEXT("RL_Shuttle")};

    for(int32 ExtraIndex=0;ExtraIndex<int32(Rose?UE_ARRAY_COUNT(RoseExtras):UE_ARRAY_COUNT(Extras));++ExtraIndex)
    {
        const TCHAR* Name=Rose?RoseExtras[ExtraIndex]:Extras[ExtraIndex];
        FSkeletalMaterial Extra;
        Extra.MaterialSlotName=Extra.ImportedMaterialSlotName=FName(Name);
        Mats.Add(Extra);
    }
    const TCHAR* EclipseFinish[]={TEXT("D_Frame"),TEXT("C_Trim"),TEXT("A_Armor"),TEXT("C_Trim"),TEXT("D_Frame"),TEXT("B_Corona"),TEXT("B_Corona"),nullptr,nullptr,
        TEXT("C_Trim"),TEXT("C_Trim"),TEXT("TrimSide"),TEXT("TrimSide"),TEXT("Letter")};
    const TCHAR* RoseFinish[]={TEXT("D_Silk"),TEXT("C_Medallion"),TEXT("B_Shell"),TEXT("D_Silk"),TEXT("D_Silk"),TEXT("A_Veil"),TEXT("C_Medallion"),nullptr,nullptr,
        TEXT("C_Medallion"),TEXT("B_Shell"),TEXT("TrimSide"),TEXT("TrimSide"),TEXT("Letter"),TEXT("Ink"),TEXT("Letter"),TEXT("Resin"),TEXT("A_Veil"),TEXT("C_Medallion")};
    const TCHAR* const* Finish=Rose?RoseFinish:EclipseFinish;
    if(Mats.Num()!=int32(Rose?UE_ARRAY_COUNT(RoseFinish):UE_ARRAY_COUNT(EclipseFinish)))return false;
    auto SlotNames=Attr.GetPolygonGroupMaterialSlotNames();
    TArray<FPolygonGroupID> Groups;
    Groups.Init(FPolygonGroupID::Invalid,Mats.Num());
    for(const FPolygonGroupID G:MD.PolygonGroups().GetElementIDs())
    {
        const int32 Index=Mats.IndexOfByPredicate([&](const FSkeletalMaterial& M)
        { return M.ImportedMaterialSlotName==SlotNames[G] || M.MaterialSlotName==SlotNames[G]; });

        if(Index==INDEX_NONE)return false;
        Groups[Index]=G;
    }
    if(Rose)Mats[4].MaterialSlotName=Mats[4].ImportedMaterialSlotName=FName(TEXT("RL_Stem"));
    TArray<FPolygonID> Retired;
    for(FPolygonID Poly:MD.Polygons().GetElementIDs())
    {
        FPolygonGroupID G=MD.GetPolygonPolygonGroup(Poly);
        if(G!=Groups[7] && G!=Groups[8])Retired.Add(Poly);
    }
    if(Retired.IsEmpty() || Groups[7]==FPolygonGroupID::Invalid || Groups[8]==FPolygonGroupID::Invalid)return false;
    for(int32 I=0;I<Mats.Num();++I)
    {
        if(!Finish[I])continue;
        const FString Path=Rose
            ?FString::Printf(TEXT("/Game/Weapons/ASH12/RoseLine_R3/Materials/M_RL_%s.M_RL_%s"),Finish[I],Finish[I])
            :FString::Printf(TEXT("/Game/Weapons/ASH12/EclipseX_R3/Materials/M_EX_%s.M_EX_%s"),Finish[I],Finish[I]);
        UMaterialInterface* Mat=LoadObject<UMaterialInterface>(nullptr,*Path);
        if(!Mat)return false;
        Mats[I].MaterialInterface=Mat;
        if(Groups[I]==FPolygonGroupID::Invalid)Groups[I]=MD.CreatePolygonGroup();
        Mats[I].ImportedMaterialSlotName=Mats[I].MaterialSlotName;
        SlotNames[Groups[I]]=Mats[I].MaterialSlotName;
    }
    MD.ReserveNewVertices(300000);MD.ReserveNewVertexInstances(1500000);
    MD.ReserveNewEdges(850000);MD.ReserveNewTriangles(510000);MD.ReserveNewPolygons(510000);
    auto P=Attr.GetVertexPositions();auto UV=Attr.GetVertexInstanceUVs();
    auto N=Attr.GetVertexInstanceNormals();auto T=Attr.GetVertexInstanceTangents();
    auto S=Attr.GetVertexInstanceBinormalSigns();auto Col=Attr.GetVertexInstanceColors();
    auto Skin=Attr.GetVertexSkinWeights();
    TSet<FName> Registered;
    for(int32 Obj=0;Obj<Count;++Obj)
    {
        int32 Slot=0,NV=0,NC=0,NT=0;Stream<<Slot<<NV<<NC<<NT;
        const FName Bone=ReadName(Stream);
        const int32 BoneIndex=Ref.FindBoneIndex(Bone);
        if(BoneIndex==INDEX_NONE || !Groups.IsValidIndex(Slot) || !Finish[Slot] || NT<=0 || NT>1000000)return false;
        TArray<FVector3f> Points;TArray<FCorner> Corners;TArray<int32> Indices;
        if(!ReadArray(Stream,Points,NV)||!ReadArray(Stream,Corners,NC)||!ReadArray(Stream,Indices,NT*3))return false;
        const UE::AnimationCore::FBoneWeight Influence(static_cast<uint16>(BoneIndex),1.f);
        TArray<FVertexID> Vertices;Vertices.Reserve(NV);
        for(const FVector3f& Point:Points)
        {
            FVertexID V=MD.CreateVertex();Vertices.Add(V);
            P[V]=FVector3f(ArtToMesh.TransformPosition(FVector(Point)));
            Skin.Set(V,MakeArrayView(&Influence,1));
        }
        // Blender and Unreal have opposite handedness and opposite front-face conventions.
        // Keep the source triangle order. The editor builds MikkTSpace from the atlas.
        for(int32 Tri=0;Tri<NT;++Tri)
        {
            FVertexInstanceID VIs[3];
            for(int32 J=0;J<3;++J)
            {
                int32 Index=Indices[Tri*3+J];if(!Corners.IsValidIndex(Index))return false;
                const FCorner& C=Corners[Index];if(!Vertices.IsValidIndex(C.Point))return false;
                const FVertexInstanceID VI=MD.CreateVertexInstance(Vertices[C.Point]);VIs[J]=VI;
                const FVector3f Normal=FVector3f(Rotation.RotateVector(FVector(C.Normal))).GetSafeNormal();
                N[VI]=Normal;
                const FVector3f Axis=FMath::Abs(Normal.Z)>.95f?FVector3f::RightVector:FVector3f::UpVector;
                T[VI]=FVector3f::CrossProduct(Axis,Normal).GetSafeNormal();S[VI]=1.f;
                if(Col.IsValid())Col[VI]=FVector4f(1,1,1,1);
                for(int32 Layer=0;Layer<UV.GetNumChannels();++Layer)UV.Set(VI,Layer,C.UV);
            }
            MD.CreateTriangle(Groups[Slot],MakeArrayView(VIs));
        }
        int32 Changes=0;Stream<<Changes;if(Changes<0||Changes>64)return false;
        for(int32 K=0;K<Changes;++K)
        {
            const FName Key=ReadName(Stream);int32 Size=0;Stream<<Size;
            TArray<int32> Map;TArray<FVector3f> Deltas;
            if(Key.IsNone()||!ReadArray(Stream,Map,Size)||!ReadArray(Stream,Deltas,Size))return false;
            if(!Registered.Contains(Key))
            {
                if(!Attr.RegisterMorphTargetAttribute(Key,false))return false;
                Registered.Add(Key);
            }
            auto Delta=Attr.GetVertexMorphPositionDelta(Key);
            for(int32 D=0;D<Size;++D)
            {
                if(!Vertices.IsValidIndex(Map[D]))return false;
                Delta[Vertices[Map[D]]]=FVector3f(Rotation.RotateVector(FVector(Deltas[D])));
            }
        }
    }
    if(Stream.IsError()||Stream.Tell()!=Stream.TotalSize())return false;
    MD.DeletePolygons(Retired);
    FElementIDRemappings Remap;MD.Compact(Remap);
    Mesh->Modify();Mesh->SetMaterials(Mats);
    Mesh->CreateMeshDescription(0,MoveTemp(MD));
    USkeletalMesh::FCommitMeshDescriptionParams Commit;Commit.bForceUpdate=true;
    if(!Mesh->CommitMeshDescription(0,Commit))return false;
    auto* Info=Mesh->GetLODInfo(0);
    if(!Info)return false;
    Info->BuildSettings.bUseFullPrecisionUVs=true;
    Info->BuildSettings.bUseHighPrecisionTangentBasis=true;
    Info->BuildSettings.bRecomputeNormals=false;Info->BuildSettings.bRecomputeTangents=true;
    Info->BuildSettings.bUseMikkTSpace=true;
    Info->BuildSettings.bRemoveDegenerates=false;
    Info->BuildSettings.ThresholdPosition=0.000001f;
    Info->BuildSettings.ThresholdUV=0.000001f;
    Info->BuildSettings.MorphThresholdPosition=0.000001f;
    Mesh->InvalidateDeriveDataCacheGUID();Mesh->Build();
    FAssetCompilingManager::Get().FinishAllCompilation();
    Mesh->MarkPackageDirty();
    UE_LOG(LogTemp,Display,TEXT("ASH12: imported %d art groups and %d fit curves"),Count,Registered.Num());
    return true;
#else
    return false;
#endif
}
