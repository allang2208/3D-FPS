#include "BlueCuffReviewCommandlet.h"
#if WITH_EDITOR
#include "BlueCuffReviewFrame.h"
#include "BlueCuffReviewClock.h"
#include "../Characters/FPSOutfitSecondaryMotion.h"
#include "../Characters/FPSBlueMageCuff.h"
#include "../Characters/FPSOutfitStairVisibility.h"
#include "../Characters/FPSOwnerRobeDrape.h"
#include "../Characters/FPSOwnerHemJump.h"
#include "../UI/ColdSteelPreviewScene.h"
#include "Camera/PlayerCameraManager.h"
#include "ClothingAsset.h"
#include "ClothingSimulationFactory.h"
#include "ClothingSimulationInstance.h"
#include "ClothingSimulationInteractor.h"
#include "ClothingSystemRuntimeTypes.h"
#include "ChaosCloth/ChaosClothConfig.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/SavePackage.h"
#include "Misc/PackageName.h"
#include "GameFramework/DefaultPawn.h"
#include "GameFramework/PawnMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Animation/AnimSequence.h"
#include "AssetCompilingManager.h"
#include "Components/SceneCaptureComponent2D.h"
#include "ContentStreaming.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "ImageUtils.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MaterialShared.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Serialization/JsonSerializer.h"
#include "ShaderCompiler.h"
#include "UObject/StrongObjectPtr.h"

void UViewClothTimingMesh::WriteTimingPose()
{
    for(auto& Simulation:GetClothingSimulationInstances())
        Simulation.AppendSimulationData(CurrentSimulationData,this,nullptr);
}

namespace KaitlinPanel { FString OriginalGarment(const FString& Key); }
namespace BlueSleeveReview
{
#include "PanelRetopoEvidence.inl"
// The timing study borrows FScopedPreview and its restoration semantics.
// Keep those two pieces in one translation unit, separate from the cuff views.
#include "KaitlinHemStudy.inl"

int32 PublishHem(const FString& Cut)
{
    return HemStudy::Publish(Cut);
}

int32 FReviewFrame::RunClothTiming()
{
#include "ViewClothTiming.inl"
    return 0;
}
}
#endif
