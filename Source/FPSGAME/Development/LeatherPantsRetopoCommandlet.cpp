#include "LeatherPantsRetopoCommandlet.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkinnedAssetCommon.h"
#include "Engine/StaticMesh.h"
#include "MeshDescription.h"
#include "Misc/FileHelper.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Serialization/BufferArchive.h"
#include "Serialization/MemoryReader.h"
#include "SkeletalMeshTypes.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshCompiler.h"
#include "StaticMeshResources.h"

#include "Misc/PackageName.h"
#include "UObject/SavePackage.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Materials/MaterialInterface.h"
#include "HAL/PlatformMisc.h"

namespace LeatherPantsRetopo
{
// Material partitions remain separate. Never read shirt-fit aliases as active trousers.
static const TCHAR* const Packages[]={
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/FinishR5/Edge/Companions/SM_WearPart_b5142757be6a"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/FinishR5/Edge/Companions/SM_WearPart_d24634020894"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/LevelsR5/Wear/SK_Final_Ranger_21cd8382d83d1e"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/LevelsR5/Wear/SK_Final_Ranger_5a057f8ad65f29"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/LevelsR5/Wear/SK_Final_Ranger_893da21902c3dd"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/LevelsR5/Wear/SK_Final_Ranger_b00f56d3a65443"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/LevelsR5/Wear/SK_Final_Ranger_ca1d467da8c059"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/LevelsR5/Wear/SK_Final_Ranger_f64885ff5f8fd8"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Fitted/SK_WL_Jason_HighBootsFit_RobeInner_ue_l_0241b33d10"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Fitted/SK_WL_Jason_HighBootsFit_ue_leather_pan_94e417deac"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Fitted/SK_WL_Jason_RobeInner_ue_leather_pants_106d0dbe69"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Fitted/SK_WL_Jason_ShortBootsFit_RobeInner_ue__32eca0fd3b"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Fitted/SK_WL_Jason_ShortBootsFit_ue_leather_pa_c50ff6b534"),
    TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Fitted/SK_WL_Jason_ue_leather_pants_42b8796de3"),
};
static constexpr int32 InputTag=0x4C505331,OutputTag=0x4C505332;

// Native UE corner layout, adapted from MinerMeshAuthoring. The solver returns
// only lists of retained corners. Original bone weights, UVs, colors, tangent
// signs and material assignments never travel through a third-party exporter.
static bool Write(UObject* Source,const FString& Folder)
{
    FBufferArchive Data;
    auto Int=[&](int32 V){Data<<V;};
    auto Float=[&](float V){Data<<V;};
    auto Vertex=[&](const FVector3f& P,const FVector3f& N,const FVector2f& UV)
    {
        Float(P.X);Float(P.Y);Float(P.Z);Float(N.X);Float(N.Y);Float(N.Z);Float(UV.X);Float(UV.Y);
    };
    Int(InputTag);
    if(auto* Sk=Cast<USkeletalMesh>(Source))
    {
        if(!Sk->GetImportedModel()||Sk->GetMeshClothingAssets().Num()||Sk->GetMorphTargets().Num()||Sk->GetLODNum()!=3)return false;
        const auto& Model=Sk->GetImportedModel()->LODModels[0];
        Int(Model.Sections.Num());
        for(const auto& S:Model.Sections)
        {
            if(S.SoftVertices.Num()!=S.NumVertices||S.HasClothingData()||S.bDisabled)return false;
            Int(S.MaterialIndex);Int(S.NumVertices);Int(S.NumTriangles);
            for(const auto& V:S.SoftVertices)
            {
                Vertex(V.Position,FVector3f(V.TangentZ),V.UVs[0]);
                for(int32 B=0;B<4;++B) Float(V.InfluenceWeights[B]?float(S.BoneMap[V.InfluenceBones[B]]):0.f);
                for(int32 B=0;B<4;++B) Float(float(V.InfluenceWeights[B])/65535.f);
            }
            for(uint32 I=0;I<S.NumTriangles*3;++I) Int(Model.IndexBuffer[S.BaseIndex+I]-S.BaseVertexIndex);
        }
    }
    else if(auto* Sm=Cast<UStaticMesh>(Source))
    {
        FStaticMeshCompilingManager::Get().FinishCompilation({Sm});
        const auto* Render=Sm->GetRenderData();
        if(!Render||!Render->LODResources.Num())return false;
        const auto& L=Render->LODResources[0];
        const auto& VB=L.VertexBuffers;
        Int(L.Sections.Num());
        for(const auto& S:L.Sections)
        {
            Int(S.MaterialIndex);Int(S.MaxVertexIndex-S.MinVertexIndex+1);Int(S.NumTriangles);
            for(uint32 I=S.MinVertexIndex;I<=S.MaxVertexIndex;++I)
            {
                Vertex(VB.PositionVertexBuffer.VertexPosition(I),VB.StaticMeshVertexBuffer.VertexTangentZ(I),
                    VB.StaticMeshVertexBuffer.GetVertexUV(I,0));
                for(int32 B=0;B<8;++B)Float(0.f);
            }
            for(uint32 I=0;I<S.NumTriangles*3;++I)Int(L.IndexBuffer.GetIndex(S.FirstIndex+I)-S.MinVertexIndex);
        }
    }
    else return false;
    IFileManager::Get().MakeDirectory(*Folder,true);
    return FFileHelper::SaveArrayToFile(Data,*(Folder/(Source->GetName()+TEXT(".src"))));
}

static bool Read(FMemoryReader& Ar,int32 Slot,int32 Vertices,int32 Triangles,TArray<uint32>& Indices)
{
    int32 M=0,V=0,N=0;Ar<<M<<V<<N;
    if(Ar.IsError()||M!=Slot||V!=Vertices||N<1||N>Triangles||N*12LL>Ar.TotalSize()-Ar.Tell())return false;
    Indices.SetNumUninitialized(N*3);Ar.Serialize(Indices.GetData(),N*12LL);
    for(const uint32 Id:Indices)if(Id>=uint32(Vertices))return false;
    return !Ar.IsError();
}

// Transfer retained complete soft vertices from the original LOD0. No weight
// reprojection, bone palette changes, tangent interpolation or cross-panel welding.
static bool Garment(USkeletalMesh* Source,USkeletalMesh* Target,FMemoryReader& Ar)
{
    if(!Target||Target->GetSkeleton()!=Source->GetSkeleton()||Target->GetLODNum()!=3||
        Source->GetMeshClothingAssets().Num()||Source->GetMorphTargets().Num())return false;
    TUniquePtr<FSkeletalMeshLODModel> Original(FSkeletalMeshLODModel::CreateCopy(&Source->GetImportedModel()->LODModels[0]));
    const auto& Base=*Original;
    FScopedSkeletalMeshPostEditChange Scope(Target,true,true);
    for(int32 L=0;L<3;++L)
    {
        int32 Parts=0;Ar<<Parts;
        if(Parts!=Base.Sections.Num())return false;
        TUniquePtr<FSkeletalMeshLODModel> Model(FSkeletalMeshLODModel::CreateCopy(&Base));
        Model->IndexBuffer.Reset();
        int32 Total=0;
        for(auto& S:Model->Sections)
        {
            TArray<uint32> Ids;
            if(!Read(Ar,S.MaterialIndex,S.NumVertices,int32(S.NumTriangles),Ids))return false;
            TArray<int32> Map;Map.Init(INDEX_NONE,S.NumVertices);
            TArray<FSoftSkinVertex> Final;
            S.BaseIndex=Model->IndexBuffer.Num();
            for(uint32 Local:Ids)
            {
                if(Map[Local]==INDEX_NONE)Map[Local]=Final.Add(S.SoftVertices[Local]);
                Model->IndexBuffer.Add(Total+Map[Local]);
            }
            S.SoftVertices=MoveTemp(Final);
            S.BaseVertexIndex=Total;S.NumVertices=S.SoftVertices.Num();Total+=S.NumVertices;
            S.NumTriangles=Ids.Num()/3;S.OverlappingVertices.Reset();
        }
        Model->NumVertices=Total;
        Model->MeshToImportVertexMap.SetNum(Total);
        Model->GetRawPointIndices().SetNum(Total);
        for(int32 I=0;I<Total;++I){Model->MeshToImportVertexMap[I]=I;Model->GetRawPointIndices()[I]=I;}
        Model->MaxImportVertex=Total-1;
        FMeshDescription MD;
        Model->GetMeshDescription(Source,0,MD);
        auto* Info=Target->GetLODInfo(L);
        Info->BuildSettings=Source->GetLODInfo(0)->BuildSettings;
        Info->BuildSettings.bRecomputeNormals=false;
        Info->BuildSettings.bRecomputeTangents=false;
        Info->BuildSettings.bRemoveDegenerates=false;
        Info->bHasBeenSimplified=false;
        Info->ReductionSettings.BaseLOD=L;
        Info->ReductionSettings.NumOfTrianglesPercentage=1.f;
        Info->ReductionSettings.NumOfVertPercentage=1.f;
        Info->ReductionSettings.MaxDeviationPercentage=0.f;
        Info->LODMaterialMap.Reset();
        Info->ScreenSize.Default=L==0?1.f:(L==1?.32f:.125f);
        Info->LODHysteresis=.012f;
        if(!Target->CreateMeshDescription(L,MoveTemp(MD))||!Target->CommitMeshDescription(L))return false;
    }
    return true;
}

// Recreate static corners from the imported tangent frames; the original
// collision body, sockets, material slots and pivot remain on the production object.
static bool Prop(UStaticMesh* Source,UStaticMesh* Target,FMemoryReader& Ar)
{
    FStaticMeshCompilingManager::Get().FinishCompilation({Source,Target});
    const auto& Base=Source->GetRenderData()->LODResources[0];
    const auto& VB=Base.VertexBuffers;
    const bool Studio=Source->GetName()==TEXT("SM_WearPart_d24634020894");
    Target->Modify();
    if(Target->GetNumSourceModels()!=3)return false;
    Target->SetAutoComputeLODScreenSize(false);
    for(int32 L=0;L<3;++L)
    {
        int32 Parts=0;Ar<<Parts;
        if(Parts!=Base.Sections.Num())return false;
        FMeshDescription MD;
        FStaticMeshAttributes Attr(MD);Attr.Register();
        auto P=Attr.GetVertexPositions();auto UV=Attr.GetVertexInstanceUVs();
        auto N=Attr.GetVertexInstanceNormals();auto X=Attr.GetVertexInstanceTangents();
        auto Sign=Attr.GetVertexInstanceBinormalSigns();auto C=Attr.GetVertexInstanceColors();
        UV.SetNumChannels(VB.StaticMeshVertexBuffer.GetNumTexCoords());
        auto Names=Attr.GetPolygonGroupMaterialSlotNames();
        TArray<FPolygonGroupID> Groups;
        for(const auto& Slot:Source->GetStaticMaterials())
        {
            const auto G=MD.CreatePolygonGroup();Groups.Add(G);
            Names[G]=Slot.ImportedMaterialSlotName.IsNone()?Slot.MaterialSlotName:Slot.ImportedMaterialSlotName;
        }
        for(const auto& S:Base.Sections)
        {
            TArray<uint32> Ids;
            const int32 Count=S.MaxVertexIndex-S.MinVertexIndex+1;
            if(!Groups.IsValidIndex(S.MaterialIndex)||!Read(Ar,S.MaterialIndex,Count,S.NumTriangles,Ids))return false;
            TArray<FVertexID> Map;Map.Init(FVertexID(INDEX_NONE),Count);
            for(int32 T=0;T<Ids.Num();T+=3)
            {
                FVertexInstanceID Corner[3];
                for(int32 K=0;K<3;++K)
                {
                    const uint32 Local=Ids[T+K],I=S.MinVertexIndex+Local;
                    auto& V=Map[Local];
                    if(V.GetValue()==INDEX_NONE){V=MD.CreateVertex();P[V]=VB.PositionVertexBuffer.VertexPosition(I);}
                    const auto W=MD.CreateVertexInstance(V);Corner[K]=W;
                    FVector3f Z=VB.StaticMeshVertexBuffer.VertexTangentZ(I).GetSafeNormal();
                    const FVector3f Tangent=VB.StaticMeshVertexBuffer.VertexTangentX(I);
                    const FVector3f Y=VB.StaticMeshVertexBuffer.VertexTangentY(I);
                    const FVector3f TangentX=(Tangent-Z*Tangent.Dot(Z)).GetSafeNormal();
                    N[W]=Z;X[W]=TangentX;Sign[W]=Z.Cross(TangentX).Dot(Y)<0?-1.f:1.f;
                    C[W]=VB.ColorVertexBuffer.GetNumVertices()>I?
                        FVector4f(VB.ColorVertexBuffer.VertexColor(I).ReinterpretAsLinear()):FVector4f(1,1,1,1);
                    for(int32 U=0;U<UV.GetNumChannels();++U)UV.Set(W,U,VB.StaticMeshVertexBuffer.GetVertexUV(I,U));
                }
                MD.CreateTriangle(Groups[S.MaterialIndex],MakeArrayView(Corner));
            }
        }
        *Target->CreateMeshDescription(L)=MoveTemp(MD);Target->CommitMeshDescription(L);
        auto& Model=Target->GetSourceModel(L);
        Model.BuildSettings=Source->GetSourceModel(0).BuildSettings;
        Model.BuildSettings.bRecomputeNormals=false;Model.BuildSettings.bRecomputeTangents=false;
        Model.BuildSettings.bGenerateLightmapUVs=false;Model.BuildSettings.BuildScale3D=FVector::OneVector;
        Model.ReductionSettings.BaseLODModel=L;Model.ReductionSettings.PercentTriangles=1;
        Model.ReductionSettings.PercentVertices=1;Model.ReductionSettings.MaxDeviation=0;
        Model.ScreenSize.Default=L==0?1.f:(L==1?(Studio?.30f:.25f):(Studio?.11f:.085f));
    }
    Target->PostEditChange();FStaticMeshCompilingManager::Get().FinishCompilation({Target});
    return Target->GetNumLODs()==3;
}

static bool Bake(UObject* Mesh,const FString& Indices)
{
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*Indices))return false;
    FMemoryReader Ar(Bytes);
    int32 Tag=0;Ar<<Tag;
    if(Tag!=OutputTag)return false;
    if(auto* Rig=Cast<USkeletalMesh>(Mesh))
    {
        if(!Garment(Rig,Rig,Ar))return false;
    }
    else if(auto* Rigid=Cast<UStaticMesh>(Mesh))
    {
        if(!Prop(Rigid,Rigid,Ar))return false;
    }
    else return false;
    return !Ar.IsError()&&Ar.Tell()==Ar.TotalSize();
}

static bool Record(UObject* Mesh,FString& Report)
{
    const FString Package=Mesh->GetOutermost()->GetName();
    if(auto* Rig=Cast<USkeletalMesh>(Mesh))
    {
        const auto* Data=Rig->GetResourceForRendering();
        if(!Data||Data->LODRenderData.Num()!=3)return false;
        for(int32 L=0;L<3;++L)
        {
            const auto& Level=Data->LODRenderData[L];
            const auto* Info=Rig->GetLODInfo(L);
            if(!Info||Level.RenderSections.Num()!=6||Rig->GetMaterials().Num()!=6)return false;
            for(int32 I=0;I<6;++I)
            {
                const auto& Section=Level.RenderSections[I];
                const int32 Override=Info->LODMaterialMap.IsValidIndex(I)?Info->LODMaterialMap[I]:INDEX_NONE;
                int32 Slot=Rig->IsValidMaterialIndex(Override)?Override:Section.MaterialIndex;
                if(Slot!=I||Section.bDisabled||Section.NumTriangles<1)return false;
                Report+=FString::Printf(TEXT("%s\t%d\t%d\t%u\t%u\t%.5f\t%s\n"),*Package,L,I,
                    uint32(Section.NumTriangles),uint32(Level.GetNumVertices()),Info->ScreenSize.Default,
                    *GetPathNameSafe(Rig->GetMaterials()[Slot].MaterialInterface.Get()));
            }
        }
        return true;
    }
    if(auto* Static=Cast<UStaticMesh>(Mesh))
    {
        const auto* Data=Static->GetRenderData();
        if(!Data||Data->LODResources.Num()!=3||Static->GetStaticMaterials().Num()!=6)return false;
        for(int32 L=0;L<3;++L)
        {
            const auto& Level=Data->LODResources[L];
            if(Level.Sections.Num()!=6)return false;
            for(int32 I=0;I<6;++I)
            {
                const auto& Section=Level.Sections[I];
                if(Section.MaterialIndex!=I||Section.NumTriangles<1)return false;
                Report+=FString::Printf(TEXT("%s\t%d\t%d\t%u\t%u\t%.5f\t%s\n"),*Package,L,I,
                    uint32(Section.NumTriangles),uint32(Level.GetNumVertices()),Data->ScreenSize[L].Default,
                    *GetPathNameSafe(Static->GetStaticMaterials()[I].MaterialInterface.Get()));
            }
        }
        return true;
    }
    return false;
}

static int32 Produce(const FString& Package,const FString& Root,const FString& Output,const FString& Mode,FString& Report)
{
    const FString Name=FPackageName::GetShortName(Package);
    const FString Path=Package+TEXT(".")+Name;
    UObject* Mesh=StaticLoadObject(UObject::StaticClass(),nullptr,*Path);
    if(!Mesh||Mesh->GetPathName()!=Path)return 10;
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(Mode==TEXT("Capture")&&!Write(Mesh,Output))return 11;
    if(Mode==TEXT("Bake"))
    {
        if(!Bake(Mesh,Root/TEXT("Topology")/(Name+TEXT(".idx"))))return 12;
        FAssetCompilingManager::Get().FinishAllCompilation();
    }
    if(!Record(Mesh,Report))return 13;
    if(Mode==TEXT("Bake"))
    {
        const FString Destination=Output/(Name+TEXT(".uasset"));
        if(IFileManager::Get().FileExists(*Destination))return 14;
        auto* PackageObject=Mesh->GetOutermost();
        PackageObject->FullyLoad();
        FSavePackageArgs Args;
        Args.TopLevelFlags=RF_Public|RF_Standalone;
        Args.SaveFlags=SAVE_NoError;
        if(!UPackage::SavePackage(PackageObject,Mesh,*Destination,Args))return 15;
    }
    UE_LOG(LogTemp,Display,TEXT("LEATHER_PANTS %s %s"),*Mode,*Name);
    return 0;
}
}
#endif

int32 ULeatherPantsRetopoCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    const FString Ticket=FPlatformMisc::GetEnvironmentVariable(TEXT("FPSGAME_QUEUE_BATCH"));
    if(Ticket.Len()!=52||Ticket.Contains(TEXT("/"))||Ticket.Contains(TEXT("\\"))||Ticket.Contains(TEXT(".")))return 2;
    const FString Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("Work/LeatherPantsRetopo-20270102"));
    FString Mode;
    if(!FParse::Value(*Params,TEXT("LeatherMode="),Mode)||
        (Mode!=TEXT("Capture")&&Mode!=TEXT("Bake")&&Mode!=TEXT("Readback")))return 3;
    const FString Output=Folder/Mode/Ticket;
    auto& Files=IFileManager::Get();
    if(Files.DirectoryExists(*Output)||!Files.MakeDirectory(*Output,true))return 4;
    FString Report=TEXT("package\tlevel\tsection\ttriangles\tlevelVertices\tscreen\tmaterial\n");
    for(const TCHAR* Path:LeatherPantsRetopo::Packages)
    {
        const int32 Code=LeatherPantsRetopo::Produce(Path,Folder,Output,Mode,Report);
        if(Code)
        {
            UE_LOG(LogTemp,Error,TEXT("LEATHER_PANTS_FAILURE %s %s code=%d"),*Mode,Path,Code);
            return Code;
        }
        CollectGarbage(RF_NoFlags);
    }
    if(!FFileHelper::SaveStringToFile(Report,*(Output/TEXT("levels.tsv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return 16;
    return 0;
#else
    return 1;
#endif
}
