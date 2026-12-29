// Read only. Query cooked-facing render sections in an editor commandlet,
// including the original binding and actual material replacements.
#if WITH_EDITOR
#include "CoreMinimal.h"
#include "../Characters/FPSBlueMageCuff.h"
#include "../Characters/FPSOwnerRobeDrape.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "AssetCompilingManager.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UObject/StrongObjectPtr.h"

namespace SoftClothInventory
{
int32 Run(const TSharedPtr<FJsonObject>& Config,const FString& Folder)
{
    const FString Dir=FPaths::ProjectDir()/TEXT("Work/SoftClothCloseout")/Folder;
    IFileManager::Get().MakeDirectory(*Dir,true);
    FString Rows=TEXT("item,role,rig,mesh,lod,vertices,triangles,active_triangles,sections,materials,cloth_sections,cloth_assets,nanite_flag,nanite_valid,screen_size,degenerate,materials_bound,path\n");
    FString Sections=TEXT("mesh,lod,section,slot,disabled,cloth,triangles,vertices,max_influences,degenerate,area_cm2,material,skinned,cloth_usage,positions,uv_normal_skin_keys\n");
    FString Materials=TEXT("path,skinned,cloth_usage,blend,two_sided\n");
    TSet<FString> Assets,Surfaces;
    int32 Failed=0;
    auto Surface=[&](const FString& Path)
    {
        auto* M=LoadObject<UMaterialInterface>(nullptr,*Path);
        if(!M||!M->GetMaterial()){UE_LOG(LogTemp,Error,TEXT("SOFT_MISSING %s"),*Path);++Failed;return;}
        if(Surfaces.Contains(Path))return;
        Surfaces.Add(Path);
        const auto* Master=M->GetMaterial();
        Materials+=FString::Printf(TEXT("%s,%d,%d,%d,%d\n"),*Path,int32(Master->GetUsageByFlag(MATUSAGE_SkeletalMesh)),
            int32(Master->GetUsageByFlag(MATUSAGE_Clothing)),int32(M->GetBlendMode()),int32(M->IsTwoSided()));
    };
    auto Inspect=[&](const FString& Item,const FString& Role,const FString& Rig,const FString& Path,const FFPSRobeCuffStyle* Style)
    {
        if(Path.IsEmpty()||Assets.Contains(Path))return;
        Assets.Add(Path);
        auto* Mesh=LoadObject<USkeletalMesh>(nullptr,*Path);
        if(!Mesh){UE_LOG(LogTemp,Error,TEXT("SOFT_MISSING %s"),*Path);++Failed;return;}
        TStrongObjectPtr<USkeletalMeshComponent> Part(NewObject<USkeletalMeshComponent>(GetTransientPackage()));
        Part->SetSkeletalMeshAsset(Mesh);
        FAssetCompilingManager::Get().FinishAllCompilation();
        const auto* Render=Mesh->GetResourceForRendering();
        if(!Render||Render->LODRenderData.IsEmpty()){++Failed;return;}
        bool Bound=true;
        if(Style)
        {
            TArray<FString> Replacements;
            FFPSBlueMageCuff::AddMaterials(Replacements,3,Style);
            for(const auto& M:Replacements)Surface(M);
            Bound=FFPSBlueMageCuff::Bind(*Part,Replacements,Style);
        }
        if(Role==TEXT("owner")&&Item==TEXT("ue_blue_mage_robe"))
        {
            const int32 Slot=Part->GetMaterialIndex(TEXT("RobeSkirt"));
            auto* M=Cast<UMaterialInterface>(FFPSOwnerRobeDrape::MaterialPath().TryLoad());
            Bound=Slot>=0&&M&&Part->GetMaterial(Slot)&&Part->GetMaterial(Slot)->GetName().StartsWith(TEXT("M_BlueMage_Skirt_"));
            if(Bound)Part->SetMaterial(Slot,M);
        }
        if(!Bound){++Failed;UE_LOG(LogTemp,Error,TEXT("SOFT_UNBOUND %s"),*Path);}
        const FString Name=Mesh->GetName();
        TArray<uint32> Indices;
        for(int32 L=0;L<Render->LODRenderData.Num();++L)
        {
            const auto& Data=Render->LODRenderData[L];
            int32 All=0,Enabled=0,Cloth=0,Bad=0;
            const auto& Positions=Data.StaticVertexBuffers.PositionVertexBuffer;
            const auto& SurfaceData=Data.StaticVertexBuffers.StaticMeshVertexBuffer;
            const auto& Colors=Data.StaticVertexBuffers.ColorVertexBuffer;
            const bool CanRead=Positions.GetVertexData()&&SurfaceData.GetTangentData()&&SurfaceData.GetTexCoordData()&&
                Data.SkinWeightVertexBuffer.GetDataVertexBuffer()->GetWeightData();
            Indices.Reset();
            if(CanRead)Data.MultiSizeIndexContainer.GetIndexBuffer(Indices);
            for(int32 S=0;S<Data.RenderSections.Num();++S)
            {
                const auto& Section=Data.RenderSections[S];
                const int32 Mat=Section.MaterialIndex;
                const bool IsCloth=Section.HasClothingData();
                const auto& Slots=Mesh->GetMaterials();
                const FString SlotName=Slots.IsValidIndex(Mat)?Slots[Mat].MaterialSlotName.ToString():TEXT("INVALID");
                auto* M=Part->GetMaterial(Mat);
                const auto* Master=M?M->GetMaterial():nullptr;
                int32 Tiny=0;
                double Area=0;
                const uint32 End=Section.BaseIndex+3u*Section.NumTriangles;
                if(CanRead&&End>uint32(Indices.Num())){++Failed;continue;}
                for(uint32 I=Section.BaseIndex;CanRead&&I<End;I+=3)
                {
                    const auto A=Positions.VertexPosition(Indices[I]),B=Positions.VertexPosition(Indices[I+1]),C=Positions.VertexPosition(Indices[I+2]);
                    const double Size=0.5*FVector3f::CrossProduct(B-A,C-A).Size();
                    Area+=Size;
                    Tiny+=int32(Size<1.e-8);
                }
                // Upper bound on weld candidates. Do not infer that identical
                // shading and skin data imply identical cloth mapping or seams.
                TSet<FVector3f> Unique;
                TSet<TArray<uint8>> Keys;
                const bool Scan=CanRead&&L==0&&(Role==TEXT("owner")||Role==TEXT("world")||Rig==TEXT("M4"));
                if(Scan)for(uint32 V=Section.BaseVertexIndex;V<Section.BaseVertexIndex+Section.NumVertices;++V)
                {
                    const auto Position=Positions.VertexPosition(V);
                    Unique.Add(Position);
                    TArray<uint8> Key;
                    Key.Reserve(128);
                    auto Push=[&](const auto& Value){Key.Append(reinterpret_cast<const uint8*>(&Value),sizeof(Value));};
                    Push(Position);Push(SurfaceData.VertexTangentX(V));Push(SurfaceData.VertexTangentZ(V));
                    for(uint32 U=0;U<SurfaceData.GetNumTexCoords();++U)Push(SurfaceData.GetVertexUV(V,U));
                    if(Colors.GetVertexData()&&Colors.GetNumVertices()>V)Push(Colors.VertexColor(V));
                    const auto Weights=Data.SkinWeightVertexBuffer.GetVertexSkinWeights(V);
                    Push(Weights.InfluenceBones);Push(Weights.InfluenceWeights);
                    Keys.Add(MoveTemp(Key));
                }
                Sections+=FString::Printf(TEXT("%s,%d,%d,%s,%d,%d,%u,%u,%d,%d,%.5f,%s,%d,%d,%d,%d\n"),*Name,L,S,*SlotName,
                    int32(Section.bDisabled),int32(IsCloth),uint32(Section.NumTriangles),uint32(Section.NumVertices),
                    int32(Section.MaxBoneInfluences),Tiny,Area,M?*M->GetPathName():TEXT("NONE"),
                    int32(Master&&Master->GetUsageByFlag(MATUSAGE_SkeletalMesh)),int32(Master&&Master->GetUsageByFlag(MATUSAGE_Clothing)),
                    Scan?Unique.Num():-1,Scan?Keys.Num():-1);
                All+=Section.NumTriangles;Bad+=Tiny;
                if(!Section.bDisabled){Enabled+=Section.NumTriangles;Cloth+=int32(IsCloth);}
            }
            const auto* Info=Mesh->GetLODInfo(L);
            Rows+=FString::Printf(TEXT("%s,%s,%s,%s,%d,%u,%d,%d,%d,%d,%d,%d,%d,%d,%.5f,%d,%d,%s\n"),
                *Item,*Role,*Rig,*Name,L,uint32(Data.GetNumVertices()),All,Enabled,Data.RenderSections.Num(),Mesh->GetMaterials().Num(),
                Cloth,Mesh->GetMeshClothingAssets().Num(),int32(Mesh->GetNaniteSettings().bEnabled),int32(Render->HasValidNaniteData()),
                Info?Info->ScreenSize.Default:0.f,Bad,int32(Bound),*Path);
        }
    };
    for(int32 Version=1;Version<=3;++Version)
    {
        TArray<FString> LayerPaths;
        FFPSBlueMageCuff::AddMaterials(LayerPaths,Version);
        for(const auto& P:LayerPaths)Surface(P);
    }
    Surface(FFPSOwnerRobeDrape::MaterialPath().ToString());
    for(const auto& Body:{FString(TEXT("Jason")),FString(TEXT("Kaitlin"))})
    {
        const auto Catalog=Body==TEXT("Jason")?Config:Config->GetObjectField(TEXT("body_variants"))->GetObjectField(TEXT("kaitlin"));
        const auto Items=Catalog->GetObjectField(TEXT("items"));
        for(const auto& Entry:Items->Values)
        {
            auto Obj=Entry.Value->AsObject();
            FString Sim;
            if(!Obj||!Obj->TryGetStringField(TEXT("cloth_simulation"),Sim)||Sim!=TEXT("blue_mage_robe_v1"))continue;
            const auto Rigs=Obj->GetObjectField(TEXT("rig_meshes"));
            const FString ItemName(*Entry.Key);
            Inspect(ItemName,TEXT("owner"),Body,Obj->GetObjectField(TEXT("owner_body_meshes"))->GetStringField(Body),nullptr);
            Inspect(ItemName,TEXT("world"),Body,Rigs->GetStringField(Body),nullptr);
            if(const auto* Style=FFPSRobeCuffStyle::Find(FName(*Entry.Key)))
                for(const auto& Rig:Rigs->Values)
                {
                    const FString RigName(*Rig.Key);
                    if(RigName==Body||RigName==TEXT("Body"))continue;
                    const FString Original=Rig.Value->AsString();
                    const FString Active=FFPSBlueMageCuff::TailoredPath(Original,Style);
                    if(Active==Original){++Failed;UE_LOG(LogTemp,Error,TEXT("SOFT_MISSING_VARIANT %s %s"),*Entry.Key,*Rig.Key);continue;}
                    Inspect(ItemName,TEXT("sleeve"),RigName,Active,Style);
                    Inspect(ItemName,TEXT("legacy"),RigName,Original,nullptr);
                }
            CollectGarbage(RF_NoFlags);
        }
    }
    Inspect(TEXT("ue_blue_mage_robe"),TEXT("legacy_hem"),TEXT("Kaitlin"),
        TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/Contact27/Hip02/SK_Blue_Kaitlin_owner.SK_Blue_Kaitlin_owner"),nullptr);
    auto Save=[&](const FString& S,const TCHAR* File){return FFileHelper::SaveStringToFile(S,*(Dir/File),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);};
    if(!Save(Rows,TEXT("meshes.csv"))||!Save(Sections,TEXT("sections.csv"))||!Save(Materials,TEXT("surfaces.csv")))return 92;
    UE_LOG(LogTemp,Display,TEXT("SOFT_INVENTORY meshes=%d materials=%d failures=%d"),Assets.Num(),Surfaces.Num(),Failed);
    return Failed?91:0;
}
}
#endif
