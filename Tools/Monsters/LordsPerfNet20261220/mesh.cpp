#include "Development/HumanoidHitVolumeAuditCommandlet.h"
#include "Engine/SkeletalMesh.h"
#include "SkeletalMeshAttributes.h"
#include "MeshDescription.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "AssetCompilingManager.h"
#include "Materials/MaterialInterface.h"
#include "UObject/SavePackage.h"
#include "Misc/PackageName.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"

#include "bench.inl"
namespace VeilSections
{
static const TCHAR* Labels[]={TEXT("Tear_WineEdge"),TEXT("Tear_Oxblood"),TEXT("Tear_Ruby"),TEXT("Brass"),TEXT("SpunGold"),TEXT("Oxide"),TEXT("Gold"),TEXT("Recess"),TEXT("Malachite0"),TEXT("Malachite1"),TEXT("Malachite2")};
static int32 Code(FString Name)
{
    Name.RemoveFromStart(TEXT("M_SW_"));
    for(int I=0;I<11;++I)if(Name==Labels[I])return I;
    return -1;
}
static bool Equivalent(USkeletalMesh* Mesh,bool New,TArray<uint64>& Records,FString& Summary)
{
    const auto* Import=Mesh->GetImportedModel();
    if(!Import||Import->LODModels.Num()!=4)return false;
    for(int L=0;L<4;++L)
    {
        const auto& Model=Import->LODModels[L];
        Summary+=FString::Printf(TEXT("%s L%d triangles=%d vertices=%d sections=%d UVs=%d bones=%d\n"),New?TEXT("after"):TEXT("before"),L,Model.IndexBuffer.Num()/3,Model.NumVertices,Model.Sections.Num(),Model.NumTexCoords,Model.RequiredBones.Num());
        for(const auto& Section:Model.Sections)
        {
            if(!Mesh->GetMaterials().IsValidIndex(Section.MaterialIndex))return false;
            const FString Material=GetNameSafe(Mesh->GetMaterials()[Section.MaterialIndex].MaterialInterface);
            if(L!=0)continue;
            const bool Combined=Material==TEXT("M_SW_Ornaments");
            if(New&&Code(Material)!=-1)return false;
            for(uint32 T=0;T<Section.NumTriangles;++T)
            {
                uint32 H=0,G=0;
                int32 First=-1;
                for(int C=0;C<3;++C)
                {
                    const auto Index=Model.IndexBuffer[Section.BaseIndex+3*T+C]-Section.BaseVertexIndex;
                    if(!Section.SoftVertices.IsValidIndex(Index))return false;
                    const auto& V=Section.SoftVertices[Index];
                    const int32 Tag=Combined?FMath::RoundToInt(V.UVs[1].X):Code(Material);
                    if(Combined&&(Tag<0||Tag>=11||V.UVs[1].X!=float(Tag)||(C&&Tag!=First)))return false;
                    First=Tag;
                    H=FCrc::MemCrc32(&V.Position,sizeof(V.Position),H);
                    H=FCrc::MemCrc32(&V.UVs[0],sizeof(V.UVs[0]),H);
                    H=FCrc::MemCrc32(&V.TangentX,sizeof(V.TangentX),H);
                    H=FCrc::MemCrc32(&V.TangentZ,sizeof(V.TangentZ),H);
                    G=FCrc::StrCrc32(Tag>=0?Labels[Tag]:*Material,G);
                    for(int J=0;J<UE_ARRAY_COUNT(V.InfluenceWeights);++J)
                        if(V.InfluenceWeights[J])
                        {
                            int32 B=Section.BoneMap[V.InfluenceBones[J]];
                            G=FCrc::MemCrc32(&B,sizeof(B),G);
                            G=FCrc::MemCrc32(&V.InfluenceWeights[J],sizeof(V.InfluenceWeights[J]),G);
                        }
                }
                Records.Add((uint64(H)<<32)|G);
            }
        }
    }
    Records.Sort();
    return true;
}
}
int32 UHumanoidHitVolumeAuditCommandlet::Main(const FString& Params)
{
    using namespace VeilSections;
    FString Report;
    if(!FParse::Value(*Params,TEXT("Report="),Report)||!FParse::Param(*Params,TEXT("WidowPrivate")))return 1;
    FString Summary;
    auto Save=[&](int CodeValue){Summary+=FString::Printf(TEXT("result=%d\n"),CodeValue);FFileHelper::SaveStringToFile(Summary,*Report);return CodeValue;};
    if(FParse::Param(*Params,TEXT("Compare")))return Save(DialCompare::Run(Summary,Report));
    FPackageName::RegisterMountPoint(TEXT("/PreOpt/"),FPaths::GetPath(Report)/TEXT("Before/Content/"));
    auto* Original=LoadObject<USkeletalMesh>(nullptr,TEXT("/PreOpt/Monsters/MineZombies/ShadowWidow/Meshes/SK_ShadowWidow.SK_ShadowWidow"));
    auto* Mesh=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Monsters/MineZombies/ShadowWidow/Meshes/SK_ShadowWidow.SK_ShadowWidow"));
    auto* Palette=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Monsters/MineZombies/ShadowWidow/Materials/M_SW_Ornaments.M_SW_Ornaments"));
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!Original||!Mesh||!Palette)return Save(2);
    TArray<uint64> A,B;
    if(!Equivalent(Original,false,A,Summary))return Save(3);
    if(FParse::Param(*Params,TEXT("Author")))
    {
        FMeshDescription* D=Mesh->GetMeshDescription(0);
        if(!D)return Save(4);
        FSkeletalMeshAttributes Attr(*D);
        auto Names=Attr.GetPolygonGroupMaterialSlotNames();auto UV=Attr.GetVertexInstanceUVs();
        Summary+=FString::Printf(TEXT("sourceUV=%d groups=%d\n"),UV.GetNumChannels(),D->PolygonGroups().Num());
        if(UV.GetNumChannels()!=1)return Save(5);
        TMap<FPolygonGroupID,int32> Merge;
        FPolygonGroupID Target;
        for(FPolygonGroupID Group:D->PolygonGroups().GetElementIDs())
        {
            const FString Name=Names[Group].ToString();int32 Tag=Code(Name);
            Summary+=FString::Printf(TEXT("Group %d %s id=%d\n"),Group.GetValue(),*Name,Tag);
            if(Tag<0)continue;
            Merge.Add(Group,Tag);
            if(!Tag)Target=Group;
        }
        if(Merge.Num()!=11||Target==FPolygonGroupID::Invalid)return Save(6);
        Mesh->Modify();Mesh->PreEditChange(nullptr);
        UV.SetNumChannels(2);
        for(const auto VI:D->VertexInstances().GetElementIDs())UV.Set(VI,1,FVector2f::ZeroVector);
        for(auto& K:Merge)
        {
            TArray<FPolygonID> Faces(D->GetPolygonGroupPolygonIDs(K.Key));
            for(const auto F:Faces)
            {
                for(const auto VI:D->GetPolygonVertexInstances(F))UV.Set(VI,1,FVector2f(float(K.Value),0));
                if(K.Key!=Target)D->SetPolygonPolygonGroup(F,Target);
            }
            if(K.Key!=Target)D->DeletePolygonGroup(K.Key);
        }
        const FName GroupName=Names[Target];
        bool Changed=false;
        for(auto& M:Mesh->GetMaterials())
        {
            if(M.ImportedMaterialSlotName==GroupName){M.MaterialInterface=Palette;Changed=true;}
        }
        if(!Changed)return Save(7);
        FElementIDRemappings Remap;D->Compact(Remap);
        if(!Mesh->CommitMeshDescription(0))return Save(8);
        Mesh->PostEditChange();Mesh->MarkPackageDirty();
        FAssetCompilingManager::Get().FinishAllCompilation();
    }
    if(!Equivalent(Mesh,true,B,Summary))return Save(9);
    uint32 Diff=0;
    for(int32 I=0;I<FMath::Min(A.Num(),B.Num());++I)Diff+=int(A[I]!=B[I]);
    Summary+=FString::Printf(TEXT("Near triangle signatures before=%d after=%d unmatched=%u\n"),A.Num(),B.Num(),Diff);
    if(A!=B||Mesh->GetSkeleton()!=Original->GetSkeleton()||Mesh->GetPhysicsAsset()!=Original->GetPhysicsAsset())return Save(10);
    if(FParse::Param(*Params,TEXT("Author")))
    {
        FSavePackageArgs Args;Args.TopLevelFlags=RF_Public|RF_Standalone;Args.SaveFlags=SAVE_NoError;
        FString Output=FPaths::GetPath(Report)/TEXT("Stage/SK_ShadowWidow.uasset");
        if(!UPackage::SavePackage(Mesh->GetOutermost(),Mesh,*Output,Args))return Save(11);
    }
    return Save(0);
}
