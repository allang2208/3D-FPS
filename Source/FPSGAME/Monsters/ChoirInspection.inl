// Read production packages through UE, including historical meshes and the shield's shared assets.
#include "Engine/Texture2D.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/Skeleton.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Sound/SoundWave.h"
#include "StaticMeshResources.h"
#include "Components/AudioComponent.h"
#include "FatZombieAnimInstance.h"
#include "RHICommandList.h"

namespace ChoirInspection
{
    // Measure the entire offscreen view between GPU timestamps. This is not a
    // per-pass profiler or a measurement of total gameplay frame time.
    static void CaptureCost(ChoirReview::FStage& Stage,const TCHAR* Label,
        const TArray<USceneComponent*>& Parts,const FString& Directory)
    {
        if(!GRHIGlobals.SupportsTimestampRenderQueries||!Stage.Capture)return;
        TArray<bool> Visible;
        for(auto* Part:Parts)Visible.Add(Part&&Part->IsVisible());
        TArray<double> On,Off;
        FString Samples=TEXT("sample,visible,view_ms\n");
        for(int32 I=-8;I<40;++I)
        {
            const bool Enabled=((I+8)%4==0||(I+8)%4==3);
            for(int32 J=0;J<Parts.Num();++J)
                if(Parts[J]&&Visible[J])Parts[J]->SetVisibility(Enabled,false);
            ++GFrameCounter;
            Stage.World->SendAllEndOfFrameUpdates();
            // Warm visibility transitions and the persistent view before measuring.
            Stage.Shot(FString());
            FRenderQueryRHIRef A,B;
            ENQUEUE_RENDER_COMMAND(PriestStampBegin)([&A](FRHICommandListImmediate& Cmd)
            {
                A=RHICreateRenderQuery(RQT_AbsoluteTime);if(A)Cmd.EndRenderQuery(A);
            });
            Stage.Capture->CaptureScene();
            ENQUEUE_RENDER_COMMAND(PriestStampEnd)([&B](FRHICommandListImmediate& Cmd)
            {
                B=RHICreateRenderQuery(RQT_AbsoluteTime);if(B)Cmd.EndRenderQuery(B);
            });
            FlushRenderingCommands();
            uint64 T0=0,T1=0;
            if(I>=0&&A&&B&&RHIGetRenderQueryResult(A,T0,true)&&RHIGetRenderQueryResult(B,T1,true)&&T1>T0)
            {
                const double Ms=double(T1-T0)*.001;
                (Enabled?On:Off).Add(Ms);
                Samples+=FString::Printf(TEXT("%d,%d,%.5f\n"),I,int32(Enabled),Ms);
            }
        }
        for(int32 J=0;J<Parts.Num();++J)if(Parts[J])Parts[J]->SetVisibility(Visible[J],false);
        FFileHelper::SaveStringToFile(Samples,*(Directory/(FString(Label)+TEXT(".csv"))),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        On.Sort();Off.Sort();
        if(On.Num()&&Off.Num())
        {
            UE_LOG(LogTemp,Display,TEXT("DHC_GPU pose=%s on=%d off=%d median=%.4f hidden=%.4f p95=%.4f peak=%.4f"),
              Label,On.Num(),Off.Num(),On[On.Num()/2],Off[Off.Num()/2],On[(On.Num()-1)*95/100],On.Last());
        }
    }
    static int32 Inventory(const FString& Directory)
    {
        TArray<FSoftObjectPath> Active,Server;
        ADarkHighPriestBoss::GatherAssetPaths(Active,true);
        ADarkHighPriestBoss::GatherAssetPaths(Server,false);
        TArray<FSoftObjectPath> All=Active;
        TArray<FString> Files;
        const FString Root=FPaths::ProjectContentDir()/TEXT("Monsters/DarkHighPriest");
        IFileManager::Get().FindFilesRecursive(Files,*Root,TEXT("*.uasset"),true,false);
        Files.Sort();
        for(const auto& File:Files)
        {
            const FString Pkg=FPackageName::FilenameToLongPackageName(File);
            All.AddUnique(FSoftObjectPath(Pkg+TEXT(".")+FPaths::GetBaseFilename(File)));
        }
        FString Rows;
        int32 Missing=0;
        TSet<FString> Materials;
        auto InspectMaterial=[&](UMaterialInterface* MI)
        {
            if(!MI)return FString(TEXT("null"));
            const FString Name=MI->GetPathName();
            if(Materials.Contains(Name))return Name;
            Materials.Add(Name);
            UMaterial* M=MI->GetMaterial();
            if(!M){++Missing;return Name;}
            Rows+=FString::Printf(TEXT("material|%s|%d|%d|%d|%d|%d|%d\n"),*Name,int32(MI->GetBlendMode()),
                M->GetUsageByFlag(MATUSAGE_Nanite),M->GetUsageByFlag(MATUSAGE_SkeletalMesh),
                M->GetUsageByFlag(MATUSAGE_MorphTargets),M->GetUsageByFlag(MATUSAGE_Clothing),
                M->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
            return Name;
        };
        for(const FSoftObjectPath& Path:All)
        {
            UObject* Loaded=Path.TryLoad();
            const FString Obj=Path.ToString();
            Rows+=FString::Printf(TEXT("asset|%s|%s|%d|%d\n"),*Obj,Loaded?*Loaded->GetClass()->GetName():TEXT("missing"),
                Active.Contains(Path),Server.Contains(Path));
            if(!Loaded){++Missing;continue;}
            if(USkeletalMesh* SK=Cast<USkeletalMesh>(Loaded))
            {
                FAssetCompilingManager::Get().FinishAllCompilation();
                const UPhysicsAsset* PA=SK->GetPhysicsAsset();
                int32 Shapes=0,Convex=0;
                if(PA)for(const auto& Body:PA->SkeletalBodySetups)if(Body)
                {
                    Shapes+=Body->AggGeom.GetElementCount();
                    Convex+=Body->AggGeom.ConvexElems.Num();
                }
                Rows+=FString::Printf(TEXT("sk|%s|%d|%d|%d|%d|%d|%d|%d|%d|%d|%s\n"),*Obj,SK->GetNaniteSettings().bEnabled,
                    SK->GetLODNum(),SK->GetMaterials().Num(),SK->GetMorphTargets().Num(),SK->GetMeshClothingAssets().Num(),
                    PA?PA->SkeletalBodySetups.Num():0,PA?PA->ConstraintSetup.Num():0,Shapes,Convex,*GetNameSafe(PA));
                const auto* Model=SK->GetImportedModel();
                const auto* Render=SK->GetResourceForRendering();
                if(Model)for(int32 L=0;L<Model->LODModels.Num();++L)
                {
                    const auto& Level=Model->LODModels[L];
                    int32 Tris=0,ClothParts=0;
                    for(const auto& Part:Level.Sections)
                    {
                        Tris+=Part.NumTriangles;
                        ClothParts+=Part.HasClothingData()?1:0;
                    }
                    const auto* Info=SK->GetLODInfo(L);
                    const auto* Buffer=Render&&Render->LODRenderData.IsValidIndex(L)?&Render->LODRenderData[L]:nullptr;
                    int32 RenderTris=0;
                    if(Buffer)for(const auto& Part:Buffer->RenderSections)if(!Part.bDisabled)RenderTris+=Part.NumTriangles;
                    Rows+=FString::Printf(TEXT("lod|%s|%d|%d|%d|%d|%d|%d|%d|%.5f|%d\n"),*Obj,L,Tris,int32(Level.NumVertices),
                        Level.Sections.Num(),ClothParts,RenderTris,Buffer?int32(Buffer->GetNumVertices()):0,
                        Info?Info->ScreenSize.Default:-1.f,Buffer?int32(Buffer->StaticVertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords()):0);
                }
                for(const auto& Slot:SK->GetMaterials())
                {
                    const FString Material=InspectMaterial(Slot.MaterialInterface);
                    Rows+=FString::Printf(TEXT("slot|%s|%s|%s\n"),*Obj,*Slot.MaterialSlotName.ToString(),*Material);
                }
            }
            else if(UStaticMesh* SM=Cast<UStaticMesh>(Loaded))
            {
                FAssetCompilingManager::Get().FinishAllCompilation();
                const auto* Body=SM->GetBodySetup();
                const auto* Render=SM->GetRenderData();
                Rows+=FString::Printf(TEXT("sm|%s|%d|%d|%d|%d|%d\n"),*Obj,SM->GetNaniteSettings().bEnabled,SM->GetNumLODs(),
                   SM->GetStaticMaterials().Num(),Body?Body->AggGeom.GetElementCount():0,Body?Body->AggGeom.ConvexElems.Num():0);
                if(Render)for(int32 L=0;L<Render->LODResources.Num();++L)
                {
                    const auto& Level=Render->LODResources[L];
                    Rows+=FString::Printf(TEXT("static_lod|%s|%d|%u|%u|%d\n"),*Obj,L,uint32(Level.GetNumTriangles()),uint32(Level.GetNumVertices()),Level.Sections.Num());
                }
                for(const auto& Slot:SM->GetStaticMaterials())InspectMaterial(Slot.MaterialInterface);
            }
            else if(auto* T=Cast<UTexture2D>(Loaded))
                Rows+=FString::Printf(TEXT("texture|%s|%d|%d|%d|%d|%s|%s|%d\n"),*Obj,T->Source.GetSizeX(),T->Source.GetSizeY(),T->NeverStream,T->SRGB,
                    *UEnum::GetValueAsString(T->CompressionSettings.GetValue()),*UEnum::GetValueAsString(T->MipGenSettings.GetValue()),int32(T->LODBias));
            else if(auto* MI=Cast<UMaterialInterface>(Loaded))InspectMaterial(MI);
            else if(auto* Wave=Cast<USoundWave>(Loaded))
                Rows+=FString::Printf(TEXT("sound|%s|%.5f|%d|%d\n"),*Obj,Wave->GetDuration(),int32(Wave->NumChannels),int32(Wave->bLooping));
            else if(auto* Clip=Cast<UAnimSequence>(Loaded))
                Rows+=FString::Printf(TEXT("clip|%s|%.5f|%s\n"),*Obj,Clip->GetPlayLength(),*GetNameSafe(Clip->GetSkeleton()));
        }
        UE_LOG(LogTemp,Display,TEXT("DHC_ASSETS inventory=%d gathered=%d server=%d missing=%d"),All.Num(),Active.Num(),Server.Num(),Missing);
        if(!FFileHelper::SaveStringToFile(Rows,*(Directory/TEXT("Inventory.txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return 9;
        return Missing?8:0;
    }
}
