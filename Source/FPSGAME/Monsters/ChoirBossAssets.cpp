#include "ChoirReachCommandlet.h"
#if WITH_EDITOR
#include "AbyssalChoirMatriarch.h"
#include "ScorchedFireMage.h"
#include "M14SoftBodyDeath.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/Material.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "StaticMeshResources.h"
#endif

// Read only. Query actual saved assets and their runtime overrides, including
// the active soft-body binding instead of assuming a corpse by directory name.
int32 UChoirReachCommandlet::ReadBossAssets()
{
#if WITH_EDITOR
    TArray<FSoftObjectPath> Paths,Server;
    AAbyssalChoirMatriarch::GatherAssetPaths(Paths,true);
    AScorchedFireMage::GatherAssetPaths(Paths,true);
    AAbyssalChoirMatriarch::GatherAssetPaths(Server,false);
    AScorchedFireMage::GatherAssetPaths(Server,false);
    const FString Bat=TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/");
    const FString Mage=TEXT("/Game/Monsters/ScorchedFireMage/");
    for (const TCHAR* Key : {TEXT("BC"),TEXT("N"),TEXT("MR")})
        Paths.AddUnique(FSoftObjectPath(Bat+TEXT("Textures/T_Choir_")+Key+TEXT(".T_Choir_")+Key));
    for (const TCHAR* Key : {TEXT("BC"),TEXT("N"),TEXT("ORM"),TEXT("Emissive")})
        Paths.AddUnique(FSoftObjectPath(Mage+TEXT("Textures/T_ScorchedFireMage_Head_")+Key+TEXT(".T_ScorchedFireMage_Head_")+Key));
    Paths.AddUnique(FSoftObjectPath(Mage+TEXT("Nova/T_Pavel_NovaLattice.T_Pavel_NovaLattice")));
    // Prior versions kept for rebuilds. Never edit these packages here.
    for (const TCHAR* Legacy : {TEXT("Meshes/SK_AbyssalChoirMatriarch"),TEXT("Corpse/SK_Choir_SoftCorpse"),TEXT("Volley/SM_Choir_Shard")})
        Paths.AddUnique(FSoftObjectPath(Bat+Legacy+TEXT(".")+FPaths::GetCleanFilename(Legacy)));
    int32 Missing=0;
    auto Material=[](UMaterialInterface* MI)
    {
        if (!MI) return FString(TEXT("unbound"));
        const UMaterial* Base=MI->GetMaterial();
        return FString::Printf(TEXT("%s(%s,blend=%d,nanite=%d,ism=%d)"),*MI->GetName(),*GetNameSafe(Base),
            int32(MI->GetBlendMode()),Base && Base->GetUsageByFlag(MATUSAGE_Nanite),
            Base && Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
    };
    for (int32 Idx=0;Idx<Paths.Num();++Idx)
    {
        const FSoftObjectPath Path=Paths[Idx];
        const FString Package=Path.GetLongPackageName();
        if (!FPackageName::DoesPackageExist(Package))
        {
            ++Missing;
            UE_LOG(LogTemp,Display,TEXT("[BossAssets] Missing %s"),*Path.ToString());
            continue;
        }
        if (!Package.StartsWith(Bat) && !Package.StartsWith(Mage) && !Package.Contains(TEXT("/Pavel/")) &&
            !Package.Contains(TEXT("ObsScholar")) && !Package.EndsWith(TEXT("SK_Jason_Base")) &&
            !Package.Contains(TEXT("/ApprenticeStaff20260927/Meshes/"))) continue;
        UObject* Object=Path.TryLoad();
        if (!Object)
        {
            ++Missing;
            UE_LOG(LogTemp,Display,TEXT("[BossAssets] Unloadable %s"),*Path.ToString());
            continue;
        }
        FString Lods,Mats;
        if (auto* SK=Cast<USkeletalMesh>(Object))
        {
            if (const auto* Model=SK->GetImportedModel())
                for (const auto& LOD:Model->LODModels)
                {
                    int32 Tris=0;
                    for (const auto& Section:LOD.Sections) Tris+=Section.NumTriangles;
                    Lods+=FString::Printf(TEXT(" %d/%d"),Tris,int32(LOD.NumVertices));
                }
            for (const auto& Slot:SK->GetMaterials()) Mats+=TEXT(" ")+Material(Slot.MaterialInterface);
            const auto* PA=SK->GetPhysicsAsset();
            UE_LOG(LogTemp,Display,TEXT("[BossAssets] SK %s Nanite=%d LOD(tri/vtx)=%s bodies=%d constraints=%d slots=%s"),
                *SK->GetName(),SK->GetNaniteSettings().bEnabled,*Lods,PA?PA->SkeletalBodySetups.Num():0,PA?PA->ConstraintSetup.Num():0,*Mats);
            if (SK->GetName()==TEXT("SK_Choir_V2"))
            {
                const auto* Binding=Cast<UMonsterSoftCorpseBinding>(SK->GetAssetUserDataOfClass(UMonsterSoftCorpseBinding::StaticClass()));
                auto* Data=Binding?Binding->Data.Get():nullptr;
                if (!Data || !Data->CorpseMesh || Data->Nodes.IsEmpty() || !Data->bRequireGroundedSleep) ++Missing;
                if (Data && Data->CorpseMesh)
                {
                    UE_LOG(LogTemp,Display,TEXT("[BossAssets] Binding %s mesh=%s nodes=%d grounded=%d"),*Data->GetPathName(),
                        *Data->CorpseMesh->GetName(),Data->Nodes.Num(),Data->bRequireGroundedSleep);
                    Paths.AddUnique(FSoftObjectPath(Data->CorpseMesh.Get()));
                }
            }
        }
        else if (auto* SM=Cast<UStaticMesh>(Object))
        {
            if (const auto* Render=SM->GetRenderData())
                for (const auto& LOD:Render->LODResources)
                    Lods+=FString::Printf(TEXT(" %u/%u"),uint32(LOD.GetNumTriangles()),uint32(LOD.GetNumVertices()));
            for (const auto& Slot:SM->GetStaticMaterials()) Mats+=TEXT(" ")+Material(Slot.MaterialInterface);
            const auto* Body=SM->GetBodySetup();
            UE_LOG(LogTemp,Display,TEXT("[BossAssets] SM %s Nanite=%d LOD(tri/vtx)=%s simple=%d convex=%d slots=%s"),
                *SM->GetName(),SM->GetNaniteSettings().bEnabled,*Lods,Body?Body->AggGeom.GetElementCount():0,
                Body?Body->AggGeom.ConvexElems.Num():0,*Mats);
        }
        else if (auto* Texture=Cast<UTexture2D>(Object))
        {
            UE_LOG(LogTemp,Display,TEXT("[BossAssets] T %s %dx%d never_stream=%d srgb=%d compression=%s"),
                *Texture->GetName(),Texture->Source.GetSizeX(),Texture->Source.GetSizeY(),Texture->NeverStream,Texture->SRGB,
                *UEnum::GetValueAsString(Texture->CompressionSettings.GetValue()));
        }
        else if (auto* MI=Cast<UMaterialInterface>(Object))
        {
            UE_LOG(LogTemp,Display,TEXT("[BossAssets] Material %s"),*Material(MI));
        }
        else if (auto* Clip=Cast<UAnimSequence>(Object))
        {
            UE_LOG(LogTemp,Display,TEXT("[BossAssets] Clip %s length=%.3f"),*Clip->GetName(),Clip->GetPlayLength());
        }
    }
    UE_LOG(LogTemp,Display,TEXT("[BossAssets] packages=%d server_preload=%d missing=%d"),Paths.Num(),Server.Num(),Missing);
    return Missing?1:0;
#else
    return 2;
#endif
}
