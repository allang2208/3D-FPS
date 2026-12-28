// Private offline asset tool. The factory stock is a visual attachment in view, world and pickup presentations.
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"
#include "PhysicsEngine/BodySetup.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "UObject/SavePackage.h"
#include "Misc/SecureHash.h"
static bool WriteStockReport(UStaticMesh* Mesh,const FString& File)
{
    auto* B=Mesh->GetBodySetup();auto* Data=Mesh->GetRenderData();
    if(!B||!Data||!Data->LODResources.Num())return false;
    FString S=FString::Printf(TEXT("stock %d %d %d %d %d %d %d\n"),int(Mesh->GetNaniteSettings().bEnabled),int(Mesh->IsNaniteEnabled()),
        int(Mesh->HasValidNaniteData()),int(B->bNeverNeedsCookedCollisionData),B->AggGeom.GetElementCount(),int(Mesh->bHasNavigationData),int(B->CollisionTraceFlag));
    for(auto& Mat:Mesh->GetStaticMaterials())S+=FString::Printf(TEXT("material %s %s\n"),*Mat.MaterialSlotName.ToString(),*GetPathNameSafe(Mat.MaterialInterface.Get()));
    for(int32 I=0;I<Data->LODResources.Num();++I){
        const auto& L=Data->LODResources[I];
        auto& VB=L.VertexBuffers;FBufferArchive Bytes;
        for(uint32 J=0;J<VB.PositionVertexBuffer.GetNumVertices();++J){
            auto P=VB.PositionVertexBuffer.VertexPosition(J);
            auto X=VB.StaticMeshVertexBuffer.VertexTangentX(J);
            auto N=VB.StaticMeshVertexBuffer.VertexTangentZ(J);
            Bytes.Serialize(&P,sizeof(P));Bytes.Serialize(&X,sizeof(X));Bytes.Serialize(&N,sizeof(N));
            for(uint32 U=0;U<VB.StaticMeshVertexBuffer.GetNumTexCoords();++U){
                auto UV=VB.StaticMeshVertexBuffer.GetVertexUV(J,U);Bytes.Serialize(&UV,sizeof(UV));
            }
            if(J<VB.ColorVertexBuffer.GetNumVertices()){FColor C=VB.ColorVertexBuffer.VertexColor(J);Bytes.Serialize(&C,sizeof(C));}
        }
        for(int32 J=0;J<int32(L.IndexBuffer.GetNumIndices());++J){uint32 T=L.IndexBuffer.GetIndex(J);Bytes<<T;}
        int Colliding=0;
        for(int32 J=0;J<L.Sections.Num();++J){
            auto Mat=L.Sections[J].MaterialIndex;auto NT=L.Sections[J].NumTriangles;Bytes<<Mat<<NT;
            Colliding+=int(Mesh->GetSectionInfoMap().Get(I,J).bEnableCollision);
        }
        S+=FString::Printf(TEXT("lod %d %d %d %d %d %s %d %.8f\n"),I,L.GetNumTriangles(),L.GetNumVertices(),L.Sections.Num(),
            int(VB.StaticMeshVertexBuffer.GetNumTexCoords()),*FMD5::HashBytes(Bytes.GetData(),Bytes.Num()),Colliding,Data->ScreenSize[I].Default);
    }
    UE_LOG(LogTemp,Display,TEXT("STOCK_REPORT %s"),*S);
    return FFileHelper::SaveStringToFile(S,*File,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}
int32 UFPSArmMotionAuditCommandlet::Main(const FString& Params)
{
    FString Out,Mode;
    if(!FParse::Value(*Params,TEXT("LodMode="),Mode)||!FParse::Value(*Params,TEXT("LodOut="),Out))return 9;
    const FString Path=TEXT("/Game/Weapons/HK416/Reworked20260930/Attachments/SM_HK416_factory_stock");
    UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,*(Path+TEXT(".SM_HK416_factory_stock")));
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!Mesh||Mesh->GetOutermost()->GetName()!=Path||!WriteStockReport(Mesh,Out/TEXT("initial.txt")))return 41;
    if(Mode==TEXT("read"))return 0;
    if(Mode!=TEXT("fix"))return 42;
    auto& Registry=FModuleManager::LoadModuleChecked<FAssetRegistryModule>("AssetRegistry").Get();
    Registry.SearchAllAssets(true);
    TArray<FName> References; Registry.GetReferencers(FName(*Path),References);
    FString Report;
    for(FName Name:References)if(Name!=FName(*Path))Report+=Name.ToString()+TEXT("\n");
    if(!FFileHelper::SaveStringToFile(Report,*(Out/TEXT("references.txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return 43;
    Mesh->Modify();
    int32 Count=Mesh->GetNumSourceModels();
    const bool Extra=Count==1&&!Mesh->GetNaniteSettings().bEnabled&&Mesh->GetRenderData()->LODResources[0].GetNumTriangles()>5000;
    if(Extra){
        Mesh->SetNumSourceModels(4);Mesh->SetAutoComputeLODScreenSize(false);
        // The one-level automatic mesh had an unset manual LOD0 screen size.
        Mesh->GetSourceModel(0).ScreenSize.Default=1.f;
        for(int32 I=1;I<4;++I){
            auto& L=Mesh->GetSourceModel(I);
            L.ReductionSettings.BaseLODModel=0;
            L.ReductionSettings.PercentTriangles=I==1?.48f:I==2?.20f:.08f;
            L.ScreenSize.Default=I==1?.16f:I==2?.065f:.025f;
        }
    }
    for(int32 I=0;I<Mesh->GetNumSourceModels();++I)
        for(int32 J=0;J<Mesh->GetNumSections(I<Count?I:0);++J){
            auto Section=Mesh->GetSectionInfoMap().Get(I<Count?I:0,J);Section.bEnableCollision=false;
            Mesh->GetSectionInfoMap().Set(I,J,Section);
            Mesh->GetOriginalSectionInfoMap().Set(I,J,Section);
        }
    Mesh->MarkAsNotHavingNavigationData();
    auto* B=Mesh->GetBodySetup();
    B->Modify();B->RemoveSimpleCollision();B->CollisionTraceFlag=CTF_UseSimpleAsComplex;
    B->bNeverNeedsCookedCollisionData=true;
    B->InvalidatePhysicsData();
    Mesh->Build(false);FAssetCompilingManager::Get().FinishAllCompilation();
    if(!WriteStockReport(Mesh,Out/TEXT("built.txt")))return 44;
    FSavePackageArgs Save;Save.TopLevelFlags=RF_Public|RF_Standalone;Save.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(Mesh->GetOutermost(),Mesh,*(Out/TEXT("stock.uasset")),Save)?0:45;
}
