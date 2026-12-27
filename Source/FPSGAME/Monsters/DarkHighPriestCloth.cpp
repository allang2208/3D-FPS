#include "DarkHighPriestBoss.h"
#include "DrownedNunClothingAsset.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "ClothingAssetFactory.h"
#include "ClothingAsset.h"
#include "ChaosCloth/ChaosClothConfig.h"
#include "LanternHuskClothingAsset.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Engine/SkeletalMesh.h"
#endif

// Reuse the bounded cloth projection for the three newly tailored single-surface guides.
// The imported armature already carries the wide, slow fold motion. Chaos contributes only
// short residual travel, never the wrist, shoulder, opening hinges or mask.
bool ADarkHighPriestBoss::BindChoirVestments(USkeletalMesh* BodyMesh,USkeletalMesh* SimulationSource)
{
#if WITH_EDITOR
    if(!BodyMesh || !SimulationSource || !BodyMesh->GetPhysicsAsset())return false;
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!BodyMesh->GetMeshClothingAssets().IsEmpty())return false;
    UPhysicsAsset* Collision=BodyMesh->GetPhysicsAsset();
    auto FindSection=[](USkeletalMesh* M,const FString& Key)
    {
        const auto& All=M->GetImportedModel()->LODModels[0].Sections;
        for(int32 I=0;I<All.Num();++I)
        {
            const auto& Mat=M->GetMaterials()[All[I].MaterialIndex];
            if(Mat.ImportedMaterialSlotName.ToString()==Key||Mat.MaterialSlotName.ToString()==Key)return I;
        }
        return int32(INDEX_NONE);
    };
    struct FPanel { const TCHAR* Id;float FromZ,ToZ,Travel; };
    const FPanel Panels[]={{TEXT("BellL"),104,48,2.6f},{TEXT("BellR"),104,48,2.6f},
        {TEXT("Cope"),82,19,3.1f}};
    auto* Shared=NewObject<UChaosClothSharedSimConfig>(BodyMesh);
    Shared->SubdivisionCount=2;Shared->IterationCount=5;Shared->MaxIterationCount=7;
    for(const auto& Panel:Panels)
    {
        // The C04 sleeve returns are sewn to their facings and share the baked fold
        // tracks. A second surface projection would separate them from the gussets.
        // The train keeps the original guided Chaos simulation on every version.
        if(BodyMesh->GetName()==TEXT("SK_DHV_Vestige")&&Panel.FromZ>90.f)continue;
        const int32 Display=FindSection(BodyMesh,FString(TEXT("DHP_Panel_"))+Panel.Id);
        const int32 Guide=FindSection(SimulationSource,FString(TEXT("DHP_Guide_"))+Panel.Id);
        if(Display<0||Guide<0)return false;
        const FString Name=FString(TEXT("DHP_Drape_"))+Panel.Id;
        FSkeletalMeshClothBuildParams Params;
        Params.AssetName=Name+TEXT("_Guide");Params.LodIndex=0;Params.SourceSection=Guide;
        Params.bRemoveFromMesh=false;Params.PhysicsAsset=Collision;
        TStrongObjectPtr<UClothingAssetCommon> Source(Cast<UClothingAssetCommon>(
            NewObject<UClothingAssetFactory>()->CreateFromSkeletalMesh(SimulationSource,Params)));
        if(!Source.IsValid()||Source->LodData.Num()!=1)return false;
        auto* Cloth=NewObject<UDrownedNunClothingAsset>(BodyMesh,FName(*Name),RF_Transactional);
        Cloth->InitializeSimulationFrom(Source.Get());Cloth->PhysicsAsset=Collision;
        auto& LOD=Cloth->LodData[0];LOD.bUseMultipleInfluences=false;LOD.bSmoothTransition=true;
        auto& Physical=LOD.PhysicalMeshData;
        const int32 N=Physical.Vertices.Num();
        // Identify the train by the longest floor sweep, independent of the FBX forward-axis conversion.
        FVector2f Tail(0,0);
        if(Panel.FromZ<90.f)
            for(const FVector3f& Pos:Physical.Vertices)
                if(Pos.Z<22.f && FVector2f(Pos.X,Pos.Y).SizeSquared()>Tail.SizeSquared())Tail=FVector2f(Pos.X,Pos.Y);
        Tail.Normalize();
        FPointWeightMap Distance(N);
        Distance.Name=TEXT("DHP_Travel");Distance.bEnabled=true;
        Distance.CurrentTarget=uint8(EWeightMapTargetCommon::MaxDistance);
        for(int32 I=0;I<N;++I)
        {
            const float Z=Physical.Vertices[I].Z;
            const float T=FMath::SmoothStep(0.f,1.f,(Panel.FromZ-Z)/(Panel.FromZ-Panel.ToZ));
            const FVector3f& Pos=Physical.Vertices[I];
            const float Rear=Panel.FromZ<90.f ? FMath::SmoothStep(-8.f,17.f,Pos.X*Tail.X+Pos.Y*Tail.Y) : 1.f;
            Distance[I]=Panel.Travel*T*Rear*FMath::Clamp((Z-.6f)/8.f,0.f,1.f);
        }
        LOD.PointWeightMaps.Reset();LOD.PointWeightMaps.Add(MoveTemp(Distance));
        auto* Config=NewObject<UChaosClothConfig>(Cloth);
        Config->Density=.48f;
        Config->bUseLegacyBackstop=false;
        Config->EdgeStiffnessWeighted={.97f,.97f};
        Config->AreaStiffnessWeighted={.93f,.93f};
        Config->bUseBendingElements=true;
        Config->BendingStiffnessWeighted={.056f,.056f};
        Config->BucklingRatio=.45f;Config->BucklingStiffnessWeighted={.026f,.026f};
        Config->TetherStiffness={.98f,.98f};Config->TetherScale={1.014f,1.014f};
        Config->bUseGeodesicDistance=true;
        Config->AnimDriveStiffness={.29f,.29f};Config->AnimDriveDamping={.21f,.21f};
        Config->CollisionThickness=1.4f;Config->FrictionCoefficient=.18f;
        Config->DampingCoefficient=.105f;Config->LocalDampingCoefficient=.33f;
        Config->bUseCCD=true;Config->bUseSelfCollisions=false;Config->bUseSelfCollisionSpheres=false;
        Config->LinearVelocityScale=FVector(.32);Config->AngularVelocityScale=.23f;
        Config->bEnableLinearVelocityClamping=true;Config->MaxLinearVelocity=FVector3f(475.f);
        Config->bEnableAngularVelocityClamping=true;Config->MaxAngularVelocity=95.f;

        Cloth->ClothConfigs.Add(Config->GetClass()->GetFName(),Config);
        Cloth->ClothConfigs.Add(Shared->GetClass()->GetFName(),Shared);
        Cloth->ApplyParameterMasks(true);Cloth->RefreshBoneMapping(BodyMesh);
        Cloth->CalculateReferenceBoneIndex();Cloth->InvalidateAllCachedData();
        {
            FScopedSkeletalMeshPostEditChange Change(BodyMesh);
            BodyMesh->Modify();
            int32 Slot=BodyMesh->GetMeshClothingAssets().Num();
            BodyMesh->AddClothingAsset(Cloth);
            if(!Cloth->BindToSkeletalMesh(BodyMesh,0,Display,0))return false;
            auto& Model=BodyMesh->GetImportedModel()->LODModels[0];
            auto& Sec=Model.Sections[Display];auto& User=Model.UserSectionsData.FindOrAdd(Sec.OriginalDataSectionIndex);
            User.CorrespondClothAssetIndex=Sec.CorrespondClothAssetIndex=Slot;
            User.ClothingData=Sec.ClothingData;User.bDisabled=Sec.bDisabled=false;
            BodyMesh->InvalidateDeriveDataCacheGUID();BodyMesh->MarkPackageDirty();
        }
        FAssetCompilingManager::Get().FinishAllCompilation();
        UE_LOG(LogTemp,Display,TEXT("DHP BOUND %s on section %d, %d simulation vertices"),Panel.Id,Display,N);
    }
    return true;
#else
    return false;
#endif
}
