// Optional geometry companion to the offline weapon icon renderer. Only the live
// LOD0 sections and visible attachments of the transient display rig are recorded.
#if WITH_EDITOR
#include "Serialization/BufferArchive.h"
#include "StaticMeshResources.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace SkeletonFitArt
{
static void Record(USkeletalMeshComponent* Host,UStaticMeshComponent* Stock,
                   const TArray<USceneComponent*>& Children,const FString& Definition,
                   const FString& Recipe,TArray<FMatrix44f>& Matrices)
{
    FString Batch;
    if(!IsRunningCommandlet() || !FParse::Value(FCommandLine::Get(),TEXT("StockFit="),Batch) ||
        !(Batch==TEXT("Baseline") || Batch==TEXT("Final") || Batch==TEXT("Refine")))return;
    const FString Root=FPaths::ProjectDir()/TEXT("Work/SkeletonFamily_20261218/R1")/Batch;
    IFileManager::Get().MakeDirectory(*Root,true);
    const FString File=Root/(Definition+TEXT("__")+FPaths::MakeValidFileName(Recipe.IsEmpty()?TEXT("factory"):Recipe));
    FBufferArchive Buf;
    auto Vector=[&](const FVector& V)
    {
        float A=float(V.X),B=float(V.Y),C=float(V.Z);Buf<<A<<B<<C;
    };
    auto Basis=[&](const FTransform& T)
    {
        Vector(T.GetLocation());
        Vector(T.TransformVector(FVector::ForwardVector));
        Vector(T.TransformVector(FVector::RightVector));
        Vector(T.TransformVector(FVector::UpVector));
    };
    Basis(Host->GetSocketTransform(TEXT("WPN_root")));
    Basis(Host->GetComponentTransform());
    const auto* Mesh=Host->GetSkeletalMeshAsset();
    FString Info=Mesh->GetPathName()+TEXT("\n");
    const auto& LOD=Mesh->GetResourceForRendering()->LODRenderData[0];
    auto* Skin=Host->GetSkinWeightBuffer(0);
    if(!Skin)return;
    int32 Kind=0,Count=LOD.StaticVertexBuffers.PositionVertexBuffer.GetNumVertices();
    Buf<<Kind<<Count;
    for(int32 I=0;I<Count;++I)
    {
        const FVector V(USkinnedMeshComponent::GetSkinnedVertexPosition(Host,I,LOD,*Skin,Matrices));
        Vector(Host->GetComponentTransform().TransformPosition(V));
    }
    TArray<uint32> Triangles;
    const auto* Indices=LOD.MultiSizeIndexContainer.GetIndexBuffer();
    for(const auto& S:LOD.RenderSections)
    {
        const auto& Mat=Mesh->GetMaterials()[S.MaterialIndex];
        if(!Host->IsMaterialSectionShown(S.MaterialIndex,0)||WeaponPresentationMaterials::IsArmSection(Mat))continue;
        Info+=FString::Printf(TEXT("0|%s|%d\n"),*Mat.MaterialSlotName.ToString(),S.NumTriangles);
        for(uint32 J=0;J<S.NumTriangles*3;++J)Triangles.Add(Indices->Get(S.BaseIndex+J));
    }
    Buf<<Triangles;
    for(auto* Child:Children)
    {
        auto* Part=Cast<UStaticMeshComponent>(Child);
        if(!Part||!Part->IsVisible()||!Part->GetStaticMesh()||!Part->GetStaticMesh()->GetRenderData())continue;
        const auto& Data=Part->GetStaticMesh()->GetRenderData()->LODResources[0];
        const auto& P=Data.VertexBuffers.PositionVertexBuffer;
        Kind=Part==Stock?1:2;
        Count=P.GetNumVertices();
        Buf<<Kind<<Count;
        Basis(Part->GetComponentTransform());
        for(int32 I=0;I<Count;++I)Vector(Part->GetComponentTransform().TransformPosition(FVector(P.VertexPosition(I))));
        const auto View=Data.IndexBuffer.GetArrayView();
        Triangles.Reset(View.Num());
        for(int32 J=0;J<View.Num();++J)Triangles.Add(View[J]);
        Buf<<Triangles;
        Info+=FString::Printf(TEXT("%d|%s|%d\n"),Kind,*Part->GetStaticMesh()->GetPathName(),Triangles.Num()/3);
    }
    FFileHelper::SaveArrayToFile(Buf,*(File+TEXT(".bin")));
    FFileHelper::SaveStringToFile(Info,*(File+TEXT(".txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}
}
#endif
