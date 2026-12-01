#include "FPSWorkerHeadAppearance.h"
#include "../Characters/FPSFaceCustomizationApply.h"
#include "../Characters/FPSFaceCustomizationTypes.h"
#include "../Characters/FPSPlayerHeadAnimInstance.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "Materials/MaterialInterface.h"

namespace FPSWorkerHeadAppearance
{
namespace
{
	struct FWorkerFaceSpec
	{
		const TCHAR* HairKey;
		FFPSFaceCustomization Face;
	};

	// 6 distinct harmonious male faces curated from Presets 07..16 (zero duplicates across Lumber Mill & Quarry).
	const FWorkerFaceSpec& GetWorkerFaceSpec(EWorkerSite Site, uint8 RoleIndex)
	{
		static const FWorkerFaceSpec LumberSpecs[3] = {
			// Lumber R0 (FellerAndSplitter · SK_Carpenter_Workwear): #13 赤焰骑士
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("messy");
				S.Face.FaceShapeId = 2; S.Face.EyeShapeId = 3; S.Face.NoseShapeId = 5; S.Face.MouthShapeId = 4;
				S.Face.EyebrowStyleId = 2; S.Face.BeardStyleId = 2; S.Face.HairColorId = 6; S.Face.EyeColorId = 4;
				S.Face.JawWidth = 10; S.Face.ChinShape = 12; S.Face.BrowDepth = 22; S.Face.NoseHeight = 18;
				S.Face.SkinToneLightness = 4; S.Face.SkinToneWarmth = 4; S.Face.HairBrightness = -22;
				return S;
			}(),
			// Lumber R1 (Sawyer · SK_MasterArtisan_Workwear V-neck): #09 优雅绅士
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("slick_back");
				S.Face.FaceShapeId = 4; S.Face.EyeShapeId = 3; S.Face.NoseShapeId = 5; S.Face.MouthShapeId = 3;
				S.Face.EyebrowStyleId = 3; S.Face.BeardStyleId = 1; S.Face.HairColorId = 1; S.Face.EyeColorId = 2;
				S.Face.JawWidth = 6; S.Face.ChinShape = 10; S.Face.CheekFullness = -8; S.Face.BrowDepth = 16; S.Face.NoseHeight = 14;
				S.Face.SkinToneLightness = 4; S.Face.SkinToneWarmth = 2; S.Face.HairBrightness = -36;
				return S;
			}(),
			// Lumber R2 (HaulerAndDriver · SK_Smith_Outfit): #16 白霜指挥
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("slick_back");
				S.Face.FaceShapeId = 4; S.Face.EyeShapeId = 6; S.Face.NoseShapeId = 5; S.Face.MouthShapeId = 5;
				S.Face.EyebrowStyleId = 2; S.Face.BeardStyleId = 4; S.Face.HairColorId = 5; S.Face.EyeColorId = 4;
				S.Face.JawWidth = 14; S.Face.ChinShape = 14; S.Face.CheekFullness = -10; S.Face.BrowDepth = 26; S.Face.NoseHeight = 12;
				S.Face.SkinToneLightness = 2; S.Face.SkinToneWarmth = -6; S.Face.HairBrightness = 0;
				return S;
			}(),
		};

		static const FWorkerFaceSpec QuarrySpecs[3] = {
			// Quarry R0 (PickaxeMiner · SK_Smith_Outfit): #15 铁血拳王
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("bald");
				S.Face.FaceShapeId = 5; S.Face.EyeShapeId = 5; S.Face.NoseShapeId = 6; S.Face.MouthShapeId = 5;
				S.Face.EyebrowStyleId = 2; S.Face.BeardStyleId = 3; S.Face.HairColorId = 0; S.Face.EyeColorId = 1;
				S.Face.JawWidth = 16; S.Face.ChinShape = 18; S.Face.CheekWidth = 8; S.Face.CheekFullness = -6;
				S.Face.BrowDepth = 28; S.Face.NoseHeight = 10; S.Face.MouthWidth = 6;
				S.Face.SkinToneLightness = -24; S.Face.SkinToneWarmth = 14; S.Face.HairBrightness = 0;
				return S;
			}(),
			// Quarry R1 (StoneMason · SK_MasterArtisan_Workwear V-neck): #07 温润书生
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("casual");
				S.Face.FaceShapeId = 1; S.Face.EyeShapeId = 3; S.Face.NoseShapeId = 2; S.Face.MouthShapeId = 2;
				S.Face.EyebrowStyleId = 1; S.Face.BeardStyleId = 0; S.Face.HairColorId = 0; S.Face.EyeColorId = 0;
				S.Face.JawWidth = -18; S.Face.ChinShape = -8; S.Face.CheekFullness = -8;
				S.Face.NoseHeight = 12; S.Face.NoseWidth = -10; S.Face.EyeTilt = 4;
				S.Face.SkinToneLightness = 16; S.Face.SkinToneWarmth = 0; S.Face.HairBrightness = 12;
				return S;
			}(),
			// Quarry R2 (HaulerAndDriver · SK_Carpenter_Workwear): #08 桀骜浪客
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("messy");
				S.Face.FaceShapeId = 2; S.Face.EyeShapeId = 5; S.Face.NoseShapeId = 3; S.Face.MouthShapeId = 3;
				S.Face.EyebrowStyleId = 3; S.Face.BeardStyleId = 0; S.Face.HairColorId = 0; S.Face.EyeColorId = 2;
				S.Face.JawWidth = -14; S.Face.ChinShape = -8; S.Face.CheekFullness = -10;
				S.Face.EyeTilt = 16; S.Face.BrowDepth = 14; S.Face.NoseHeight = 14; S.Face.MouthWidth = 6;
				S.Face.SkinToneLightness = 10; S.Face.SkinToneWarmth = -4; S.Face.HairBrightness = 0;
				return S;
			}(),
		};

		const uint8 Clamped = FMath::Clamp<uint8>(RoleIndex, 0, 2);
		return (Site == EWorkerSite::LumberMill) ? LumberSpecs[Clamped] : QuarrySpecs[Clamped];
	}

	UGroomComponent* SpawnWorkerGroom(
		AActor* Owner,
		USkeletalMeshComponent* HeadMesh,
		const TCHAR* AssetPath,
		const TCHAR* BindingPath,
		UMaterialInterface* HairMat,
		FName RoleTag,
		float MaxDrawDistCm)
	{
		if (!Owner || !HeadMesh || !AssetPath || !BindingPath) return nullptr;
		auto* Asset = LoadObject<UGroomAsset>(nullptr, AssetPath);
		auto* Binding = LoadObject<UGroomBindingAsset>(nullptr, BindingPath);
		if (!Asset || !Binding)
		{
			UE_LOG(LogTemp, Warning, TEXT("WORKER_HEAD missing groom or binding: %s / %s"), AssetPath, BindingPath);
			return nullptr;
		}

		auto* Groom = NewObject<UGroomComponent>(Owner, NAME_None, RF_Transient);
		Owner->AddInstanceComponent(Groom);
		Groom->ComponentTags.Add(RoleTag);
		Groom->SetupAttachment(HeadMesh);
		Groom->SetRelativeTransform(FTransform::Identity);
		Groom->SetGroomAsset(Asset, Binding, false);
		Groom->SimulationSettings.bOverrideSettings = true;
		Groom->SimulationSettings.SolverSettings.bEnableSimulation = false;
		Groom->bUseAttachParentBound = true;
		Groom->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Groom->SetGenerateOverlapEvents(false);
		Groom->SetReceivesDecals(false);
		Groom->LDMaxDrawDistance = MaxDrawDistCm;
		if (HairMat)
		{
			for (int32 Slot = 0; Slot < Groom->GetNumMaterials(); ++Slot)
			{
				Groom->SetMaterial(Slot, HairMat);
			}
		}
		Groom->RegisterComponent();
		Groom->AddTickPrerequisiteComponent(HeadMesh);
		return Groom;
	}
} // namespace

void ClearWorkerHeadGrooms(TArray<TObjectPtr<UGroomComponent>>& HeadGrooms)
{
	for (TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (IsValid(Groom))
		{
			Groom->DestroyComponent();
		}
	}
	HeadGrooms.Reset();
}

void ApplyWorkerHead(
	AActor* Owner,
	USkeletalMeshComponent* BodyMesh,
	USkeletalMeshComponent* HeadMesh,
	TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
	EWorkerSite Site,
	uint8 RoleIndex,
	float MaxDrawDistCm)
{
	if (!Owner || !BodyMesh || !HeadMesh) return;

	ClearWorkerHeadGrooms(HeadGrooms);

	// Dedicated server never renders worker faces or HairStrands grooms.
	if (Owner->GetNetMode() == NM_DedicatedServer)
	{
		HeadMesh->SetSkeletalMeshAsset(nullptr);
		HeadMesh->SetVisibility(false);
		HeadMesh->SetComponentTickEnabled(false);
		return;
	}

	USkeletalMesh* HeadSK = LoadObject<USkeletalMesh>(nullptr, FPSFaceCatalog::CustomizableHeadMeshPath);
	if (!HeadSK)
	{
		UE_LOG(LogTemp, Error, TEXT("WORKER_HEAD missing customizable head mesh: %s"), FPSFaceCatalog::CustomizableHeadMeshPath);
		return;
	}

	const FWorkerFaceSpec& Spec = GetWorkerFaceSpec(Site, RoleIndex);

	// Replace legacy LeaderPose head with MetaHuman customizable head driven by CopyPoseFromMesh
	// (aligns SK_Smith_Body pelvis +4.500 cm offset to exact 0.000 mm with all 3 workwear collars).
	HeadMesh->SetLeaderPoseComponent(nullptr);
	HeadMesh->SetupAttachment(BodyMesh);
	HeadMesh->SetRelativeTransform(FTransform::Identity);
	HeadMesh->SetSkeletalMeshAsset(HeadSK);
	HeadMesh->SkinCacheUsage.Init(ESkinCacheUsage::Enabled, FMath::Max(1, HeadSK->GetLODNum()));
	HeadMesh->SetForcedLOD(1); // Keep LOD0 active up to LDMaxDrawDistance so 40 MFC_* morphs never pop to neutral
	HeadMesh->SetDisablePostProcessBlueprint(true);
	HeadMesh->bUseAttachParentBound = true;
	HeadMesh->VisibilityBasedAnimTickOption = BodyMesh->VisibilityBasedAnimTickOption;
	HeadMesh->bEnableUpdateRateOptimizations = BodyMesh->bEnableUpdateRateOptimizations;
	HeadMesh->LDMaxDrawDistance = MaxDrawDistCm;

	if (auto* FaceMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::FaceMaterialPath))
	{
		HeadMesh->SetMaterialByName(TEXT("lambert1"), FaceMat);
	}
	if (auto* EyeMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::EyeMaterialPath))
	{
		HeadMesh->SetMaterialByName(TEXT("mat_eye"), EyeMat);
	}

	HeadMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	HeadMesh->SetAnimInstanceClass(UFPSPlayerHeadAnimInstance::StaticClass());
	HeadMesh->InitAnim(true);
	HeadMesh->SetComponentTickEnabled(true);
	HeadMesh->AddTickPrerequisiteComponent(BodyMesh);

	UMaterialInterface* HairMat = LoadObject<UMaterialInterface>(nullptr, FPSFaceCatalog::HairMaterialPath);

	// 1. Eyelashes
	if (UGroomComponent* G = SpawnWorkerGroom(Owner, HeadMesh, FPSFaceCatalog::EyelashGroomPath, FPSFaceCatalog::EyelashBindingPath, HairMat, TEXT("HeadEyelashes"), MaxDrawDistCm))
	{
		HeadGrooms.Add(G);
	}
	// 2. Eyebrows
	const auto& BrowOpt = FPSFaceCatalog::EyebrowStyles[FMath::Min<uint8>(Spec.Face.EyebrowStyleId, FPSFaceCatalog::EyebrowStyleCount - 1)];
	if (UGroomComponent* G = SpawnWorkerGroom(Owner, HeadMesh, BrowOpt.GroomAssetPath, BrowOpt.BindingAssetPath, HairMat, TEXT("HeadEyebrows"), MaxDrawDistCm))
	{
		HeadGrooms.Add(G);
	}
	// 3. Beard (optional)
	const auto& BeardOpt = FPSFaceCatalog::BeardStyles[FMath::Min<uint8>(Spec.Face.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
	if (BeardOpt.GroomAssetPath && BeardOpt.BindingAssetPath)
	{
		if (UGroomComponent* G = SpawnWorkerGroom(Owner, HeadMesh, BeardOpt.GroomAssetPath, BeardOpt.BindingAssetPath, HairMat, TEXT("HeadBeard"), MaxDrawDistCm))
		{
			HeadGrooms.Add(G);
		}
	}
	// 4. Scalp hair (optional — bald skips cleanly)
	const int32 HairIdx = FPSFaceCatalog::FindHairIndex(FName(Spec.HairKey), false);
	const auto& HairOpt = FPSFaceCatalog::HairStyles[HairIdx];
	if (HairOpt.GroomAssetPath && HairOpt.BindingAssetPath)
	{
		if (UGroomComponent* G = SpawnWorkerGroom(Owner, HeadMesh, HairOpt.GroomAssetPath, HairOpt.BindingAssetPath, HairMat, TEXT("HeadScalpHair"), MaxDrawDistCm))
		{
			HeadGrooms.Add(G);
		}
	}

	// Apply 40 regional/sculpt morphs, iris color, hair/brow/beard color, and head-to-body skin tone sync (arms/hands).
	FPSFaceCustomizationApply::ApplyAll(HeadMesh, BodyMesh, HeadGrooms, Spec.Face);

	// Tuck shirt-covered clavicle/shoulder skirt inside all 3 worker outfits & recess lower V-neck chest cleanly
	// so 0.0 mm collarbone poking and 0.0 mm collar gaps occur during chopping, sawing, mining, chiseling, and driving.
	HeadMesh->SetMorphTarget(TEXT("MFC_WorkerCollarTuck"), 1.0f);
	if (HeadMesh->IsRegistered() && !HeadMesh->IsRunningParallelEvaluation())
	{
		HeadMesh->RefreshBoneTransforms();
	}
	HeadMesh->MarkRenderDynamicDataDirty();
}

void SetWorkerHeadVisibility(
	USkeletalMeshComponent* HeadMesh,
	const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
	bool bVisible,
	bool bRTVisible)
{
	if (HeadMesh)
	{
		HeadMesh->SetVisibility(bVisible);
		HeadMesh->SetHiddenInGame(!bVisible);
		HeadMesh->SetComponentTickEnabled(bVisible);
		HeadMesh->SetVisibleInRayTracing(bVisible && bRTVisible);
	}
	for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (!IsValid(Groom)) continue;
		Groom->SetVisibility(bVisible);
		Groom->SetHiddenInGame(!bVisible);
		Groom->SetComponentTickEnabled(bVisible);
		Groom->SetVisibleInRayTracing(bVisible && bRTVisible);
	}
}

void SetWorkerHeadRayTracing(
	USkeletalMeshComponent* HeadMesh,
	const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
	bool bWantRT)
{
	if (HeadMesh) HeadMesh->SetVisibleInRayTracing(bWantRT);
	for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (IsValid(Groom)) Groom->SetVisibleInRayTracing(bWantRT);
	}
}
} // namespace FPSWorkerHeadAppearance
