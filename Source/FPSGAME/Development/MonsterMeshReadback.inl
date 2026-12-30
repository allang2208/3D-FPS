// Optional, read-only cold package inspection for the monster spacing commandlet.
#include "AssetCompilingManager.h"
#include "Engine/SkeletalMeshLODSettings.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Misc/FileHelper.h"

namespace MonsterMeshReadback
{
static int32 Run(const FString& Params)
{
    FString Input;
    TArray<FString> Targets;
    if(!FParse::Value(*Params,TEXT("RigManifest="),Input) ||
        !FFileHelper::LoadFileToStringArray(Targets,*Input) || Targets.IsEmpty())return 2;
    int32 Failed=0;
    for(const auto& Path:Targets)
    {
        if(!Path.StartsWith(TEXT("/Game/")) || Path.Contains(TEXT("."))){++Failed;continue;}
        const FString Object=Path+TEXT(".")+FPaths::GetCleanFilename(Path);
        USkeletalMesh* Skin=LoadObject<USkeletalMesh>(nullptr,*Object);
        if(!Skin){++Failed;continue;}
        if(Skin->IsCompiling())FAssetCompilingManager::Get().FinishAllCompilation();
        const auto* Data=Skin->GetResourceForRendering();
        const UPhysicsAsset* Physics=Skin->GetPhysicsAsset();
        int32 Bodies=0,Shapes=0,Simple=0;
        if(Physics)for(const USkeletalBodySetup* Body:Physics->SkeletalBodySetups)
        {
            if(!Body)continue;
            ++Bodies;
            Shapes+=Body->AggGeom.GetElementCount();
            if(Body->CollisionTraceFlag==CTF_UseSimpleAsComplex)++Simple;
        }
        UE_LOG(LogTemp,Display,TEXT("MESH_AUDIT path=%s nanite=%d lods=%d settings=%s slots=%d bones=%d physics=%s bodies=%d shapes=%d simple=%d"),
            *Path,int32(Skin->GetNaniteSettings().bEnabled),Skin->GetLODNum(),*GetPathNameSafe(Skin->GetLODSettings()),
            Skin->GetMaterials().Num(),Skin->GetRefSkeleton().GetNum(),*GetNameSafe(Physics),Bodies,Shapes,Simple);
        if(!Data||Data->LODRenderData.IsEmpty()){++Failed;continue;}
        for(int32 L=0;L<Data->LODRenderData.Num();++L)
        {
            const auto& R=Data->LODRenderData[L];
            const auto* Info=Skin->GetLODInfo(L);
            if(!Info){++Failed;continue;}
            int32 Tris=0,Sections=0,Cloth=0,Bad=0;
            for(const auto& S:R.RenderSections)
            {
                if(S.bDisabled||!S.NumTriangles)continue;
                Tris+=S.NumTriangles;++Sections;
                if(S.HasClothingData())++Cloth;
                if(!Skin->GetMaterials().IsValidIndex(S.MaterialIndex))++Bad;
            }
            UE_LOG(LogTemp,Display,TEXT("MESH_LOD path=%s lod=%d verts=%d tris=%d screen=%.5f hyst=%.4f sections=%d cloth=%d bad=%d uv=%d"),
                *Path,L,int32(R.GetNumVertices()),Tris,Info->ScreenSize.Default,Info->LODHysteresis,Sections,Cloth,Bad,
                int32(R.StaticVertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords()));
        }
    }
    UE_LOG(LogTemp,Display,TEXT("MESH_DONE requested=%d failed=%d"),Targets.Num(),Failed);
    return Failed?1:0;
}
}
