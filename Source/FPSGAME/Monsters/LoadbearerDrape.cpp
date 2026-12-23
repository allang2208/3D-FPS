#include "LoadbearerLord.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "MonsterCombatComponent.h"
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
#endif

void ALoadbearerLord::UpdateDrape(float Delta)
{
    auto* M=GetMesh();
    DrapeProbe-=Delta;
    if(DrapeProbe<=0.f)
    {
        DrapeProbe=.16f;
        bool bNear=false;
        if(M->WasRecentlyRendered(.32f) && !Combat->IsImmobileReaction())
        {
            const double Radius=bDrapeVisible?1680.:1390.;
            for(auto It=GetWorld()->GetPlayerControllerIterator(); It; ++It)
                if(const auto* PC=It->Get(); PC && PC->IsLocalController())
                {
                    FVector Location;FRotator Rotation;
                    PC->GetPlayerViewPoint(Location,Rotation);
                    if(FVector::DistSquared(Location,GetActorLocation())<FMath::Square(Radius))
                    {
                        bNear=true;break;
                    }
                }
        }
        bDrapeVisible=bNear;
    }
    // The source LOD alone carries the three-panel simulation. Keep server pose updates authoritative.
    if(bDrapeVisible && M->GetForcedLOD()!=1) M->SetForcedLOD(1);
    const bool bReady=bDrapeVisible && M->GetPredictedLODLevel()==0;
    if(bReady && M->IsClothingSimulationSuspended())
    {
        M->bEnableUpdateRateOptimizations=false;
        M->ResumeClothingSimulation();
        M->ForceClothNextUpdateTeleportAndReset();
    }
    M->ClothBlendWeight=FMath::FInterpConstantTo(M->ClothBlendWeight,bReady?1.f:0.f,Delta,5.5f);
    if(!bDrapeVisible && M->ClothBlendWeight<=0.f)
    {
        if(!M->IsClothingSimulationSuspended()) M->SuspendClothingSimulation();
        if(M->GetForcedLOD()==1) M->SetForcedLOD(0);
        M->bEnableUpdateRateOptimizations=!HasAuthority();
    }
}

bool ALoadbearerLord::BindLoadbearerDrape(USkeletalMesh* BodyMesh,USkeletalMesh* SimulationSource)
{
#if WITH_EDITOR
    if(!BodyMesh || !SimulationSource) return false;
    const FString BodyPath=BodyMesh->GetPathName();
    const bool bFullApron=BodyPath==TEXT("/Game/Monsters/Loadbearer/ClothCatchV26/SK_LB_Unbound.SK_LB_Unbound");
    if((!bFullApron && BodyPath!=TEXT("/Game/Monsters/Loadbearer/SweepV5/SK_LB_Draped.SK_LB_Draped") &&
        BodyPath!=TEXT("/Game/Monsters/Loadbearer/Phase2V19/SK_LB_Unbound.SK_LB_Unbound"))
        || BodyMesh->GetSkeleton()!=SimulationSource->GetSkeleton() || !BodyMesh->GetPhysicsAsset())return false;
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!BodyMesh->GetImportedModel() || BodyMesh->GetImportedModel()->LODModels.IsEmpty() ||
       !SimulationSource->GetImportedModel() || SimulationSource->GetImportedModel()->LODModels.IsEmpty() ||
       SimulationSource->GetImportedModel()->LODModels[0].Sections.Num()!=1) return false;
    int32 Display=INDEX_NONE;
    auto& Sections=BodyMesh->GetImportedModel()->LODModels[0].Sections;
    for(int32 I=0;I<Sections.Num();++I)
    {
        const auto& Mat=BodyMesh->GetMaterials()[Sections[I].MaterialIndex];
        if(Mat.ImportedMaterialSlotName.ToString().Contains(TEXT("LooseHem")) || Mat.MaterialSlotName.ToString().Contains(TEXT("LooseHem"))) Display=I;
    }
    if(Display<0 || !BodyMesh->GetMeshClothingAssets().IsEmpty())return false;
    const FReferenceSkeleton& Ref=BodyMesh->GetRefSkeleton();
    TArray<FTransform> Frames=Ref.GetRefBonePose();
    for(int32 I=1; I<Frames.Num(); ++I)Frames[I]*=Frames[Ref.GetParentIndex(I)];
    // Dedicated inset colliders, never the gameplay hit volumes or simulated corpse bodies.
    auto* Collision=NewObject<UPhysicsAsset>(BodyMesh,TEXT("LB_HemGuides"),RF_Transactional);
    auto Capsule=[&](FName From,FName To,double T0,double T1,double Forward,float R)
    {
        const int32 I=Ref.FindBoneIndex(From), J=Ref.FindBoneIndex(To);
        if(I<0 || J<0)return;
        const FVector A=Frames[I].GetLocation(),B=Frames[J].GetLocation();
        const FVector P=FMath::Lerp(A,B,T0)+FVector(0,Forward,0);
        const FVector Q=FMath::Lerp(A,B,T1)+FVector(0,Forward,0);
        USkeletalBodySetup* Shape=nullptr;
        for(USkeletalBodySetup* Existing:Collision->SkeletalBodySetups) if(Existing->BoneName==From) Shape=Existing;
        if(!Shape)
        {
            Shape=NewObject<USkeletalBodySetup>(Collision);
            Shape->BoneName=From;
            Collision->SkeletalBodySetups.Add(Shape);
        }
        FKSphylElem C;
        C.Center=Frames[I].InverseTransformPosition((P+Q)*.5);
        C.Rotation=FRotationMatrix::MakeFromZ(Frames[I].InverseTransformVectorNoScale(Q-P)).Rotator();
        C.Radius=R;C.Length=float((P-Q).Size());
        Shape->AggGeom.SphylElems.Add(C);
    };
    for(const TCHAR* Suffix:{TEXT("l"),TEXT("r")})
    {
        const FName Thigh(*FString::Printf(TEXT("thigh_%s"),Suffix));
        const FName Calf(*FString::Printf(TEXT("calf_%s"),Suffix));
        const FName Foot(*FString::Printf(TEXT("foot_%s"),Suffix));
        const FName Ball(*FString::Printf(TEXT("ball_%s"),Suffix));
        Capsule(Thigh,Calf,.21,.88,4.,17.0f);
        Capsule(Thigh,Calf,.25,.92,-5.,16.0f);
        Capsule(Thigh,Calf,.87,1.03,1.5,16.5f);
        Capsule(Calf,Foot,.03,.62,1.0,13.f);
        Capsule(Calf,Foot,.6,.95,0.,11.5f);
        Capsule(Foot,Ball,.07,.91,0.,10.f);
    }
    if(bFullApron)
    {
        // Near-floor support only in the cloth physics asset. The root is at
        // foot level. Capsules overlap to avoid a sharp ridge under a fold.
        const int32 Root=Ref.FindBoneIndex(TEXT("root"));
        if(Root==INDEX_NONE)return false;
        auto* Ground=NewObject<USkeletalBodySetup>(Collision);
        Ground->BoneName=TEXT("root");
        Collision->SkeletalBodySetups.Add(Ground);
        for(double Y : {-68.,-10.,48.,106.,164.})
        {
            FKSphylElem Guide;
            Guide.Center=Frames[Root].InverseTransformPosition(FVector(0.,Y,-108.));
            Guide.Rotation=FRotationMatrix::MakeFromZ(Frames[Root].InverseTransformVectorNoScale(FVector::ForwardVector)).Rotator();
            Guide.Radius=107.f;Guide.Length=192.f;
            Ground->AggGeom.SphylElems.Add(Guide);
        }
    }
    Collision->UpdateBodySetupIndexMap();Collision->SetPreviewMesh(BodyMesh,false);
    FSkeletalMeshClothBuildParams Params;
    Params.AssetName=TEXT("LB_HemSource");
    Params.LodIndex=0;Params.SourceSection=0;Params.bRemoveFromMesh=false;
    Params.PhysicsAsset=Collision;
    TStrongObjectPtr<UClothingAssetCommon> Source(Cast<UClothingAssetCommon>(
        NewObject<UClothingAssetFactory>()->CreateFromSkeletalMesh(SimulationSource,Params)));
    if(!Source.IsValid() || Source->LodData.Num()!=1)return false;
    // Reuse the bounded prism mapping used for ragged double-sided hems in this project.
    auto* Cloth=NewObject<ULanternHuskClothingAsset>(BodyMesh,TEXT("LB_ThreeHems"),RF_Transactional);
    Cloth->InitializeSimulationFrom(Source.Get());
    Cloth->PhysicsAsset=Collision;
    auto& LOD=Cloth->LodData[0];
    LOD.bUseMultipleInfluences=false;
    LOD.bSmoothTransition=true;
    auto& Physical=LOD.PhysicalMeshData;
    const int32 N=Physical.Vertices.Num();
    FPointWeightMap Distance(N), Radius(N), Offset(N);
    Distance.Name=TEXT("LB_Travel");Radius.Name=TEXT("LB_Backstop");Offset.Name=TEXT("LB_Clearance");
    Distance.bEnabled=Radius.bEnabled=Offset.bEnabled=true;
    Distance.CurrentTarget=uint8(EWeightMapTargetCommon::MaxDistance);
    Radius.CurrentTarget=uint8(EWeightMapTargetCommon::BackstopRadius);
    Offset.CurrentTarget=uint8(EWeightMapTargetCommon::BackstopDistance);
    int32 Free=0;
    for(int32 I=0;I<N;++I)
    {
        const auto& P=Physical.Vertices[I];
        const bool bSide=P.X<-48.f && P.Y>-100.f;
        const bool bRear=P.Y<-96.f;
        const bool bFront=bFullApron && !bSide && !bRear;
        // Mesh coordinates are centimetres. Reserve the stitched region on
        // either side where the original front cloth meets the thighs.
        const float SideSeam=bFront?FMath::SmoothStep(22.f,34.f,FMath::Abs(P.X+5.f)):0.f;
        const float PinHeight=bFront?FMath::Lerp(105.f,69.f,SideSeam):66.f;
        const float T=FMath::Clamp((PinHeight-P.Z)/(bFront?96.f:bRear||bSide?28.f:57.f),0.f,1.f);
        Distance[I]=bFront ? 47.f*FMath::Pow(T,.94f) : (bSide?12.f:bRear?16.f:25.f)*FMath::Pow(T,.83f);
        Radius[I]=T>0.f?(bFront?4.5f:8.f):0.f;
        Offset[I]=T>0.f?(bFront?3.5f:1.2f):0.f;
        if(T>0.f)++Free;
    }
    LOD.PointWeightMaps.Reset();
    LOD.PointWeightMaps.Add(MoveTemp(Distance));LOD.PointWeightMaps.Add(MoveTemp(Radius));LOD.PointWeightMaps.Add(MoveTemp(Offset));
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
    Config->AnimDriveStiffness={.11f,.11f};Config->AnimDriveDamping={.21f,.21f};
    Config->CollisionThickness=1.4f;Config->FrictionCoefficient=.18f;
    Config->DampingCoefficient=.056f;Config->LocalDampingCoefficient=.19f;
    Config->bUseCCD=true;Config->bUseSelfCollisions=false;Config->bUseSelfCollisionSpheres=false;
    Config->LinearVelocityScale=FVector(.5);Config->AngularVelocityScale=.35f;
    Config->bEnableLinearVelocityClamping=true;Config->MaxLinearVelocity=FVector3f(475.f);
    Config->bEnableAngularVelocityClamping=true;Config->MaxAngularVelocity=95.f;
    if(bFullApron)
    {
        Config->Density=.40f;
        Config->AreaStiffnessWeighted={.96f,.96f};
        Config->BendingStiffnessWeighted={.031f,.031f};
        Config->BucklingStiffnessWeighted={.015f,.015f};
        Config->AnimDriveStiffness={.028f,.028f};
        Config->AnimDriveDamping={.135f,.135f};
        Config->FrictionCoefficient=.135f;
        Config->LocalDampingCoefficient=.125f;
        Config->AngularVelocityScale=.22f;
    }
    Cloth->ClothConfigs.Add(Config->GetClass()->GetFName(),Config);
    auto* Shared=NewObject<UChaosClothSharedSimConfig>(Cloth);
    Shared->SubdivisionCount=3;Shared->IterationCount=7;Shared->MaxIterationCount=9;
    Cloth->ClothConfigs.Add(Shared->GetClass()->GetFName(),Shared);
    Cloth->ApplyParameterMasks(true);Cloth->RefreshBoneMapping(BodyMesh);
    Cloth->CalculateReferenceBoneIndex();Cloth->InvalidateAllCachedData();
    FScopedSkeletalMeshPostEditChange Change(BodyMesh);
    BodyMesh->Modify();
    BodyMesh->AddClothingAsset(Cloth);
    if(!Cloth->BindToSkeletalMesh(BodyMesh,0,Display,0))return false;
    auto& Model=BodyMesh->GetImportedModel()->LODModels[0];
    auto& Sec=Model.Sections[Display];
    auto& User=Model.UserSectionsData.FindOrAdd(Sec.OriginalDataSectionIndex);
    User.CorrespondClothAssetIndex=Sec.CorrespondClothAssetIndex=0;
    User.ClothingData=Sec.ClothingData;
    User.bDisabled=Sec.bDisabled=false;
    BodyMesh->InvalidateDeriveDataCacheGUID();
    BodyMesh->MarkPackageDirty();
    UE_LOG(LogTemp,Display,TEXT("LOADBEARER_HEM vertices=%d fixed=%d free=%d colliders=%d bindings=%d"),N,N-Free,Free,Collision->SkeletalBodySetups.Num(),Sec.ClothMappingDataLODs.Num());
    return Free>0 && Free<N && Sec.ClothMappingDataLODs.Num()>0;
#else
    return false;
#endif
}
