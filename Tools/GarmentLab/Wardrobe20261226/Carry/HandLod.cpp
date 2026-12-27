// Hand-picked ribbon sections and distance meshes. Only usable by the private commandlet.
#include "GuardPoseLibrary.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Components/SkeletalMeshComponent.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Engine/SkinnedAssetCommon.h"
#include "MeshDescription.h"
#include "StaticMeshCompiler.h"
#include "Misc/FileHelper.h"
#include "Serialization/MemoryReader.h"

int32 UGuardPoseLibrary::InspectionLOD(USkeletalMeshComponent* Part,int32 Index)
{
    if(!IsRunningCommandlet()||!Part||Index<0||Index>=Part->GetNumLODs())return -1;
    Part->bIgnoreLeaderPoseComponentLOD=true;
    Part->bSyncAttachParentLOD=false;
    Part->OverrideMinLOD(Index);
    Part->SetForcedLOD(Index+1);
    Part->UpdateLODStatus();
    Part->MarkRenderStateDirty();
    return Part->GetPredictedLODLevel();
}
int32 UGuardPoseLibrary::FitRibbonLevels(USkeletalMesh* Mesh,const FString& File)
{
    if(!IsRunningCommandlet()||!Mesh||!Mesh->GetPathName().StartsWith(TEXT("/Game/Characters/BackpackFit20261024/"))
        ||!Mesh->GetName().StartsWith(TEXT("SK_Web_"))||Mesh->GetLODNum()!=1||Mesh->GetMorphTargets().Num()||Mesh->GetMeshClothingAssets().Num())return -1;
    TArray<uint8> Raw;
    if(!FFileHelper::LoadFileToArray(Raw,*File))return -2;
    FMemoryReader Ar(Raw);
    int32 Tag=0;Ar<<Tag;
    if(Tag!=270312&&Tag!=270313)return -3;
    FScopedSkeletalMeshPostEditChange Scope(Mesh,true,true);
    Mesh->SetLODSettings(nullptr);
    TUniquePtr<FSkeletalMeshLODModel> Original(FSkeletalMeshLODModel::CreateCopy(&Mesh->GetImportedModel()->LODModels[0]));
    // CommitMeshDescription also updates the corresponding imported section
    // mapping. Allocate it before committing either manually authored level.
    auto* Imported=Mesh->GetImportedModel();
    while(Imported->LODModels.Num()<3)
        Imported->LODModels.Add(FSkeletalMeshLODModel::CreateCopy(Original.Get()));
    Mesh->SetNumSourceModels(3);
    for(int32 L=(Tag==270313?0:1);L<=2;++L)
    {
        TUniquePtr<FSkeletalMeshLODModel> Model(FSkeletalMeshLODModel::CreateCopy(Original.Get()));
        TArray<uint32> Tri;
        int32 Start=0;
        TArray<int32> Map;
        for(auto& Section:Model->Sections)
        {
            int32 N=0,F=0;Ar<<N<<F;
            if(N<3||F<1||N>int32(Section.NumVertices)||F>int32(Section.NumTriangles))return -4;
            if(!L&&(N!=int32(Section.NumVertices)||F!=int32(Section.NumTriangles)))return -10;
            TArray<FSoftSkinVertex> New;New.Reserve(N);
            for(int32 I=0;I<N;++I)
            {
                int32 Key=-1;FVector3f D;Ar<<Key<<D;
                if(!Section.SoftVertices.IsValidIndex(Key)||(!L&&Key!=I)||D.ContainsNaN()||D.Size()>2.25f)return -5;
                auto V=Section.SoftVertices[Key];V.Position+=D;
                New.Add(V);Map.Add(Start+I);
            }
            Section.BaseVertexIndex=Start;Section.NumVertices=N;
            Section.BaseIndex=Tri.Num();Section.NumTriangles=F;
            Section.SoftVertices=MoveTemp(New);
            for(int32 I=0;I<3*F;++I)
            {
                int32 Id=-1;Ar<<Id;
                if(Id<0||Id>=N)return -6;
                Tri.Add(Id+Start);
            }
            Start+=N;
        }
        Model->NumVertices=Start;
        Model->MeshToImportVertexMap=MoveTemp(Map);
        Model->MaxImportVertex=Start-1;
        Model->IndexBuffer=MoveTemp(Tri);
        FMeshDescription Desc;
        Model->GetMeshDescription(Mesh,0,Desc);
        auto* Info=Mesh->GetLODInfo(L);
        if(!Info)return -7;
        if(L>0)Info->ScreenSize.Default=(L==1)?.36f:.14f;
        Info->LODMaterialMap.Reset();Info->bHasBeenSimplified=false;
        Info->ReductionSettings.BaseLOD=L;
        Info->ReductionSettings.NumOfTrianglesPercentage=1.f;
        Info->ReductionSettings.NumOfVertPercentage=1.f;
        Info->ReductionSettings.MaxDeviationPercentage=0.f;
        Info->BuildSettings=Mesh->GetLODInfo(0)->BuildSettings;
        Info->BuildSettings.bRecomputeNormals=false;
        Info->BuildSettings.bRecomputeTangents=false;
        Info->BuildSettings.bRemoveDegenerates=false;
        if(!Mesh->CreateMeshDescription(L,MoveTemp(Desc))||!Mesh->CommitMeshDescription(L))return -8;
    }
    return Ar.IsError()||Ar.Tell()!=Raw.Num()?-9:3;
}

bool UGuardPoseLibrary::ReduceDisplay(UStaticMesh* Mesh,const TArray<float>& Ratios)
{
    if(!IsRunningCommandlet()||!Mesh||!Mesh->GetPathName().StartsWith(TEXT("/Game/Characters/"))||Ratios.Num()<3||Ratios.Num()>4)return false;
    // Always simplify from the imported high-resolution mesh. Keep it editable.
    Mesh->SetNumSourceModels(Ratios.Num());
    Mesh->SetAutoComputeLODScreenSize(false);
    const float Screens[]={1.f,.36f,.145f,.063f};
    for(int32 L=0;L<Ratios.Num();++L)
    {
        auto& Part=Mesh->GetSourceModel(L);
        Part.ScreenSize.Default=Screens[L];
        if(L>0)Part.BuildSettings=Mesh->GetSourceModel(0).BuildSettings;
        if(Ratios[L]<=0||Ratios[L]>1)return false;
        Part.ReductionSettings.BaseLODModel=0;
        Part.ReductionSettings.PercentTriangles=Ratios[L];
        Part.ReductionSettings.PercentVertices=1.f;
        Part.ReductionSettings.MaxDeviation=0.f;
    }
    TArray<UStaticMesh*> Targets={Mesh};
    UStaticMesh::BatchBuild(Targets,true);
    FStaticMeshCompilingManager::Get().FinishCompilation(Targets);
    return true;
}
