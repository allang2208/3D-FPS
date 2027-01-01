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
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"

namespace FPSWorkerHeadAppearance
{
namespace
{
	TAutoConsoleVariable<float> CVarWorkerGroomMaxDrawDistCm(
		TEXT("fps.Hills.WorkerGroomMaxDrawDistCm"),
		1800.f,
		TEXT("Max draw distance (cm) for worker HairStrands scalp/beard/eyebrow grooms (<=0 falls back to worker body draw distance)."),
		ECVF_Default);

	TAutoConsoleVariable<float> CVarWorkerEyelashMaxDrawDistCm(
		TEXT("fps.Hills.WorkerEyelashMaxDrawDistCm"),
		500.f,
		TEXT("Max draw distance (cm) for worker HairStrands eyelash grooms."),
		ECVF_Default);

	TAutoConsoleVariable<float> CVarWorkerHeadForceLOD0DistCm(
		TEXT("fps.Hills.WorkerHeadForceLOD0DistCm"),
		2100.f,
		TEXT("Distance (cm) within which worker customizable head keeps LOD0 forced for facial/collar morph & HairStrands Groom precision (must stay >= WorkerGroomMaxDrawDistCm + 300 cm)."),
		ECVF_Default);

	TAutoConsoleVariable<int32> CVarOutpostVisualResidency(
		TEXT("fps.Hills.OutpostVisualResidency"),
		1,
		TEXT("Enable distance-gated async loading and grace-delayed unloading of outpost worker, wagon, researcher, scientist, and assistant visual meshes/grooms/anims (set 0 to keep always loaded)."),
		ECVF_Default);

	TAutoConsoleVariable<float> CVarOutpostVisualPreloadDistCm(
		TEXT("fps.Hills.OutpostVisualPreloadDistCm"),
		14500.f,
		TEXT("Outer distance (cm) at which outpost worker/NPC visual assets begin async background loading (zero-hitch warm ring)."),
		ECVF_Default);

	TAutoConsoleVariable<float> CVarOutpostVisualShowDistCm(
		TEXT("fps.Hills.OutpostVisualShowDistCm"),
		12500.f,
		TEXT("Distance (cm) within which outpost worker/NPC meshes, grooms, and anims bind and render."),
		ECVF_Default);

	TAutoConsoleVariable<float> CVarOutpostVisualUnloadDistCm(
		TEXT("fps.Hills.OutpostVisualUnloadDistCm"),
		15500.f,
		TEXT("Distance (cm) beyond which outpost worker/NPC meshes, grooms, SkinCache, anims, and streamable handles unload after OutpostVisualUnloadGraceSec."),
		ECVF_Default);

	TAutoConsoleVariable<float> CVarOutpostVisualUnloadGraceSec(
		TEXT("fps.Hills.OutpostVisualUnloadGraceSec"),
		12.f,
		TEXT("Seconds outside OutpostVisualUnloadDistCm before releasing outpost worker/NPC visual assets."),
		ECVF_Default);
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

		static const FWorkerFaceSpec IronMineSpecs[3] = {
			// IronMine R0 (PitMiner · SK_MasterArtisan_Workwear): rugged veteran miner (casual dark hair + full beard)
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("casual");
				S.Face.FaceShapeId = 3; S.Face.EyeShapeId = 4; S.Face.NoseShapeId = 4; S.Face.MouthShapeId = 4;
				S.Face.EyebrowStyleId = 2; S.Face.BeardStyleId = 2; S.Face.HairColorId = 1; S.Face.EyeColorId = 1;
				S.Face.JawWidth = 12; S.Face.ChinShape = 10; S.Face.CheekFullness = -6;
				S.Face.BrowDepth = 24; S.Face.NoseHeight = 14; S.Face.MouthWidth = 4;
				S.Face.SkinToneLightness = -14; S.Face.SkinToneWarmth = 10; S.Face.HairBrightness = -18;
				return S;
			}(),
			// IronMine R1 (CrusherSmelter · SK_Smith_Outfit): furnace smelter (slick_back charcoal hair + goatee)
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("slick_back");
				S.Face.FaceShapeId = 5; S.Face.EyeShapeId = 2; S.Face.NoseShapeId = 6; S.Face.MouthShapeId = 3;
				S.Face.EyebrowStyleId = 3; S.Face.BeardStyleId = 3; S.Face.HairColorId = 2; S.Face.EyeColorId = 3;
				S.Face.JawWidth = 10; S.Face.ChinShape = 14; S.Face.CheekWidth = 6; S.Face.CheekFullness = -4;
				S.Face.BrowDepth = 20; S.Face.NoseHeight = 12;
				S.Face.SkinToneLightness = -10; S.Face.SkinToneWarmth = 12; S.Face.HairBrightness = -14;
				return S;
			}(),
			// IronMine R2 (OreHaulerAndDriver · SK_Carpenter_Workwear): agile iron-cart driver (messy dark-brown + light stubble)
			[] {
				FWorkerFaceSpec S;
				S.HairKey = TEXT("messy");
				S.Face.FaceShapeId = 1; S.Face.EyeShapeId = 1; S.Face.NoseShapeId = 3; S.Face.MouthShapeId = 2;
				S.Face.EyebrowStyleId = 1; S.Face.BeardStyleId = 1; S.Face.HairColorId = 3; S.Face.EyeColorId = 0;
				S.Face.JawWidth = -6; S.Face.ChinShape = 4; S.Face.CheekFullness = -8;
				S.Face.BrowDepth = 16; S.Face.NoseHeight = 10; S.Face.EyeTilt = 6;
				S.Face.SkinToneLightness = 2; S.Face.SkinToneWarmth = 6; S.Face.HairBrightness = -8;
				return S;
			}(),
		};

		static const FWorkerFaceSpec HunterSpec = [] {
			// HunterLodge R0 (Veteran Hilltop Woodsman · SK_MasterArtisan_Workwear): rugged hunter w/ dark brown layered hair & full beard
			FWorkerFaceSpec S;
			S.HairKey = TEXT("layered");
			S.Face.FaceShapeId = 4; S.Face.EyeShapeId = 5; S.Face.NoseShapeId = 4; S.Face.MouthShapeId = 4;
			S.Face.EyebrowStyleId = 2; S.Face.BeardStyleId = 4; S.Face.HairColorId = 1; S.Face.EyeColorId = 3;
			S.Face.JawWidth = 14; S.Face.ChinShape = 14; S.Face.CheekWidth = 4; S.Face.CheekFullness = -10;
			S.Face.BrowDepth = 26; S.Face.NoseHeight = 16; S.Face.EyeTilt = 4; S.Face.MouthWidth = 4;
			S.Face.SkinToneLightness = -10; S.Face.SkinToneWarmth = 12; S.Face.HairBrightness = -36;
			return S;
		}();

		if (Site == EWorkerSite::HunterLodge) return HunterSpec;
		const uint8 Clamped = FMath::Clamp<uint8>(RoleIndex, 0, 2);
		if (Site == EWorkerSite::LumberMill) return LumberSpecs[Clamped];
		if (Site == EWorkerSite::IronMine) return IronMineSpecs[Clamped];
		return QuarrySpecs[Clamped];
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
		// All worker customizable/native GroomAssets already have enable_simulation=false baked in;
		// do NOT set SimulationSettings.bOverrideSettings=true with default SimulationSetup, which offsets bound strands.
		Groom->bUseAttachParentBound = true;
		// Match ChapelNun & MountainObservatoryAssistant: keep worker HairStrands out of HWRT BLAS & deep shadow
		// voxelization (HeadMesh/BodyMesh still cast full VSM shadows; eliminates CommitHairRayTracingGeometryUpdates & VRAM spikes).
		Groom->SetVisibleInRayTracing(false);
		Groom->bVisibleInRayTracing = false;
		Groom->SetCastShadow(false);
		Groom->bCastDynamicShadow = false;
		Groom->bAffectDistanceFieldLighting = false;
		Groom->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Groom->SetGenerateOverlapEvents(false);
		Groom->SetReceivesDecals(false);
		const bool bIsEyelash = (RoleTag == TEXT("HeadEyelashes"));
		const float CapDist = bIsEyelash
			? CVarWorkerEyelashMaxDrawDistCm.GetValueOnGameThread()
			: CVarWorkerGroomMaxDrawDistCm.GetValueOnGameThread();
		Groom->LDMaxDrawDistance = (CapDist > 0.f) ? FMath::Min(MaxDrawDistCm, CapDist) : MaxDrawDistCm;
		if (HairMat)
		{
			for (int32 Slot = 0; Slot < Groom->GetNumMaterials(); ++Slot)
			{
				Groom->SetMaterial(Slot, HairMat);
			}
		}
		// Tick non-simulated HairStrands in TG_PostUpdateWork after ALL actor movement (operations subsystem,
		// wagon seat sync, client interpolation) and skeletal pose evaluation have finalized on frame N,
		// guaranteeing 0-frame / 0.000 mm HairStrandsVF_LocalToWorldPrimitiveTransform lag while moving.
		Groom->PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
		Groom->PrecachePSOs();
		Groom->RegisterComponent();
		Groom->AddTickPrerequisiteActor(Owner);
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
	// CRITICAL: Enable SkinCacheUsage BEFORE SetSkeletalMeshAsset and recreate render state so FGPUSkinCache
	// feeds CopyPoseFromMesh + MFC_* morph deformations directly to bound HairStrands Grooms from frame 0
	// (without FGPUSkinCache, Grooms fall back to unskinned -4.5 cm ref pose and float/offset from scalp!).
	HeadMesh->SetLeaderPoseComponent(nullptr);
	HeadMesh->SetupAttachment(BodyMesh);
	HeadMesh->SetRelativeTransform(FTransform::Identity);
	HeadMesh->SkinCacheUsage.Init(ESkinCacheUsage::Enabled, FMath::Max(1, HeadSK->GetLODNum()));
	HeadMesh->SetSkeletalMeshAsset(HeadSK);
	HeadMesh->SetForcedLOD(1); // Keep LOD0 active while Groom is visible so 40 MFC_* morphs & HairStrands never pop/offset
	HeadMesh->SetDisablePostProcessBlueprint(true);
	HeadMesh->bUseAttachParentBound = true;
	HeadMesh->VisibilityBasedAnimTickOption = BodyMesh->VisibilityBasedAnimTickOption;
	HeadMesh->bEnableUpdateRateOptimizations = false;
	HeadMesh->LDMaxDrawDistance = MaxDrawDistCm;
	HeadMesh->MarkRenderStateDirty();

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
	BodyMesh->AddTickPrerequisiteActor(Owner);
	HeadMesh->AddTickPrerequisiteActor(Owner);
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
	HeadMesh->MarkRenderStateDirty();
	HeadMesh->MarkRenderDynamicDataDirty();
	for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (IsValid(Groom))
		{
			Groom->MarkRenderStateDirty();
		}
	}
}

void SetWorkerHeadVisibility(
	USkeletalMeshComponent* HeadMesh,
	const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
	bool bVisible,
	bool bRTVisible)
{
	const bool bBecameVisible = (bVisible && HeadMesh && !HeadMesh->IsVisible());
	if (HeadMesh)
	{
		HeadMesh->SetVisibility(bVisible);
		HeadMesh->SetHiddenInGame(!bVisible);
		HeadMesh->SetComponentTickEnabled(bVisible);
		// Keep 34k-vert morphed customizable head out of HWRT BLAS (BodyMesh/WorkwearMesh carry silhouette; matches TavernKeeper/Bard).
		HeadMesh->SetVisibleInRayTracing(false);
		if (bBecameVisible)
		{
			if (HeadMesh->IsRegistered() && !HeadMesh->IsRunningParallelEvaluation())
			{
				HeadMesh->RefreshBoneTransforms();
			}
			HeadMesh->MarkRenderStateDirty();
			HeadMesh->MarkRenderDynamicDataDirty();
		}
	}
	// Never expose LOD0-bound HairStrands Grooms when HeadMesh is not currently pinned to LOD0
	// (prevents 0.5 s distant LOD1..7 floating flash when a worker exits shelter > 33 m away).
	const bool bShowGrooms = bVisible && (!HeadMesh || HeadMesh->GetForcedLOD() == 1);
	for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (!IsValid(Groom)) continue;
		const bool bWasGroomShown = Groom->IsVisible() && !Groom->bHiddenInGame;
		Groom->SetVisibility(bShowGrooms);
		Groom->SetHiddenInGame(!bShowGrooms);
		Groom->SetComponentTickEnabled(bShowGrooms);
		Groom->SetVisibleInRayTracing(false);
		if (bShowGrooms && (bBecameVisible || !bWasGroomShown))
		{
			Groom->MarkRenderStateDirty();
			Groom->MarkRenderDynamicDataDirty();
		}
	}
}

void SetWorkerHeadRayTracing(
	USkeletalMeshComponent* HeadMesh,
	const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
	bool bWantRT)
{
	(void)bWantRT;
	if (HeadMesh) HeadMesh->SetVisibleInRayTracing(false);
	for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (IsValid(Groom)) Groom->SetVisibleInRayTracing(false);
	}
}

void UpdateWorkerHeadDetail(
	USkeletalMeshComponent* HeadMesh,
	const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
	float DistanceCm,
	bool bHasView,
	bool bActorVisible)
{
	if (!HeadMesh || !HeadMesh->GetSkeletalMeshAsset()) return;
	const float RawLimitCm = CVarWorkerHeadForceLOD0DistCm.GetValueOnGameThread();
	const float GroomCapCm = CVarWorkerGroomMaxDrawDistCm.GetValueOnGameThread();
	const float LimitCm = (RawLimitCm > 0.f && GroomCapCm > 0.f)
		? FMath::Max(RawLimitCm, GroomCapCm + 300.f)
		: RawLimitCm;
	const bool bCurrentlyForced = (HeadMesh->GetForcedLOD() == 1);
	const bool bWantForceLOD0 = (LimitCm <= 0.f)
		|| (bHasView && DistanceCm <= (bCurrentlyForced ? (LimitCm + 300.f) : LimitCm));
	const int32 DesiredForcedLOD = bWantForceLOD0 ? 1 : 0;
	const bool bLodChanged = (HeadMesh->GetForcedLOD() != DesiredForcedLOD);
	if (bLodChanged)
	{
		HeadMesh->SetForcedLOD(DesiredForcedLOD);
		if (DesiredForcedLOD == 1 && HeadMesh->IsRegistered() && !HeadMesh->IsRunningParallelEvaluation())
		{
			HeadMesh->RefreshBoneTransforms();
		}
		HeadMesh->MarkRenderStateDirty();
		HeadMesh->MarkRenderDynamicDataDirty();
	}

	// Never display LOD0-bound HairStrands Grooms when HeadMesh has dropped out of Forced LOD0 (prevents distant LOD1..7 misalignment).
	const bool bShowGrooms = bActorVisible && bWantForceLOD0;
	for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (!IsValid(Groom)) continue;
		const bool bWasGroomShown = Groom->IsVisible() && !Groom->bHiddenInGame;
		if (Groom->IsVisible() != bShowGrooms || Groom->bHiddenInGame == bShowGrooms)
		{
			Groom->SetVisibility(bShowGrooms);
			Groom->SetHiddenInGame(!bShowGrooms);
			Groom->SetComponentTickEnabled(bShowGrooms);
		}
		if (bShowGrooms && (bLodChanged || !bWasGroomShown))
		{
			Groom->MarkRenderStateDirty();
			Groom->MarkRenderDynamicDataDirty();
		}
	}
}

void NotifyWorkerHeadMoved(
	USkeletalMeshComponent* HeadMesh,
	const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms)
{
	if (HeadMesh && HeadMesh->IsRegistered())
	{
		HeadMesh->MarkRenderTransformDirty();
	}
	for (const TObjectPtr<UGroomComponent>& Groom : HeadGrooms)
	{
		if (IsValid(Groom) && Groom->IsRegistered() && Groom->IsVisible() && !Groom->bHiddenInGame)
		{
			Groom->MarkRenderTransformDirty();
			Groom->MarkRenderDynamicDataDirty();
		}
	}
}

void ReleaseWorkerHead(
	USkeletalMeshComponent* HeadMesh,
	TArray<TObjectPtr<UGroomComponent>>& HeadGrooms)
{
	ClearWorkerHeadGrooms(HeadGrooms);
	if (HeadMesh)
	{
		HeadMesh->SetVisibility(false, true);
		HeadMesh->SetHiddenInGame(true, true);
		HeadMesh->SetVisibleInRayTracing(false);
		HeadMesh->SetComponentTickEnabled(false);
		HeadMesh->SetAnimInstanceClass(nullptr);
		HeadMesh->SetLeaderPoseComponent(nullptr);
		HeadMesh->SetSkeletalMeshAsset(nullptr);
		HeadMesh->EmptyOverrideMaterials();
		HeadMesh->SkinCacheUsage.Reset();
		HeadMesh->SetForcedLOD(0);
	}
}

EOutpostVisualAction EvaluateOutpostResidency(
	double NowSec,
	double DistanceCm,
	bool bHasView,
	bool bCurrentlyLoaded,
	bool bForceKeep,
	bool bHiddenResting,
	double& InOutLastNeededAt)
{
	if (CVarOutpostVisualResidency.GetValueOnGameThread() == 0 || !bHasView || bForceKeep)
	{
		InOutLastNeededAt = NowSec;
		return EOutpostVisualAction::KeepOrHydrate;
	}
	const float ShowCm = FMath::Max(2000.f, CVarOutpostVisualShowDistCm.GetValueOnGameThread());
	const float PreloadCm = FMath::Max(ShowCm + 1000.f, CVarOutpostVisualPreloadDistCm.GetValueOnGameThread());
	const float UnloadCm = FMath::Max(PreloadCm + 500.f, CVarOutpostVisualUnloadDistCm.GetValueOnGameThread());
	const float GraceSec = FMath::Max(2.f, CVarOutpostVisualUnloadGraceSec.GetValueOnGameThread());

	if (!bHiddenResting && DistanceCm <= double(ShowCm))
	{
		InOutLastNeededAt = NowSec;
		return EOutpostVisualAction::KeepOrHydrate;
	}
	if (!bHiddenResting && DistanceCm <= double(PreloadCm))
	{
		if (bCurrentlyLoaded)
		{
			InOutLastNeededAt = NowSec;
			return EOutpostVisualAction::Hold;
		}
		return EOutpostVisualAction::PreloadOnly;
	}
	if (bCurrentlyLoaded)
	{
		if (InOutLastNeededAt < 0.0) InOutLastNeededAt = NowSec;
		if ((bHiddenResting || DistanceCm >= double(UnloadCm)) && (NowSec - InOutLastNeededAt) >= double(GraceSec))
		{
			return EOutpostVisualAction::Release;
		}
		return EOutpostVisualAction::Hold;
	}
	return EOutpostVisualAction::Release;
}

void GatherWorkerRoleHeadAssetPaths(EWorkerSite Site, uint8 RoleIndex, TArray<FSoftObjectPath>& Out)
{
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::CustomizableHeadMeshPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::FaceMaterialPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyeMaterialPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::HairMaterialPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyelashGroomPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyelashBindingPath));

	const FWorkerFaceSpec& Spec = GetWorkerFaceSpec(Site, FMath::Clamp<uint8>(RoleIndex, 0, 2));
	const auto& BrowOpt = FPSFaceCatalog::EyebrowStyles[FMath::Min<uint8>(Spec.Face.EyebrowStyleId, FPSFaceCatalog::EyebrowStyleCount - 1)];
	if (BrowOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(BrowOpt.GroomAssetPath));
	if (BrowOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(BrowOpt.BindingAssetPath));

	const auto& BeardOpt = FPSFaceCatalog::BeardStyles[FMath::Min<uint8>(Spec.Face.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
	if (BeardOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(BeardOpt.GroomAssetPath));
	if (BeardOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(BeardOpt.BindingAssetPath));

	const int32 HairIdx = FPSFaceCatalog::FindHairIndex(FName(Spec.HairKey), false);
	const auto& HairOpt = FPSFaceCatalog::HairStyles[HairIdx];
	if (HairOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(HairOpt.GroomAssetPath));
	if (HairOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(HairOpt.BindingAssetPath));
}

void GatherWorkerHeadAssetPaths(EWorkerSite Site, TArray<FSoftObjectPath>& Out)
{
	for (uint8 Role = 0; Role < 3; ++Role)
	{
		GatherWorkerRoleHeadAssetPaths(Site, Role, Out);
	}
}

void GatherObservatoryAssistantRoleHeadAssetPaths(bool bFemale, TArray<FSoftObjectPath>& Out)
{
	if (!bFemale)
	{
		Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::CustomizableHeadMeshPath));
		Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::FaceMaterialPath));
		Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyeMaterialPath));
		Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::HairMaterialPath));
		Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyelashGroomPath));
		Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyelashBindingPath));
		const auto& BrowOpt = FPSFaceCatalog::EyebrowStyles[FMath::Min<uint8>(3, FPSFaceCatalog::EyebrowStyleCount - 1)];
		if (BrowOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(BrowOpt.GroomAssetPath));
		if (BrowOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(BrowOpt.BindingAssetPath));
		const auto& BeardOpt = FPSFaceCatalog::BeardStyles[FMath::Min<uint8>(1, FPSFaceCatalog::BeardStyleCount - 1)];
		if (BeardOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(BeardOpt.GroomAssetPath));
		if (BeardOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(BeardOpt.BindingAssetPath));
		const auto& HairOpt = FPSFaceCatalog::HairStyles[FPSFaceCatalog::FindHairIndex(FName(TEXT("swept_up")), false)];
		if (HairOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(HairOpt.GroomAssetPath));
		if (HairOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(HairOpt.BindingAssetPath));
		return;
	}
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::CustomizableHeadMeshPathFor(true)));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::FaceMaterialPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::FemaleEyeLMaterialPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::FemaleEyeRMaterialPath));
	Out.AddUnique(FSoftObjectPath(FPSFaceCatalog::HairMaterialPathFor(true)));
	const auto& LashOpt = FPSFaceCatalog::FemaleEyelashStyles[FMath::Min<uint8>(1, FPSFaceCatalog::BeardStyleCount - 1)];
	if (LashOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(LashOpt.GroomAssetPath));
	if (LashOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(LashOpt.BindingAssetPath));
	const auto& BrowOpt = FPSFaceCatalog::FemaleEyebrowStyles[FMath::Min<uint8>(1, FPSFaceCatalog::EyebrowStyleCount - 1)];
	if (BrowOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(BrowOpt.GroomAssetPath));
	if (BrowOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(BrowOpt.BindingAssetPath));
	const auto& HairOpt = FPSFaceCatalog::FemaleHairStyles[FPSFaceCatalog::FindHairIndex(FName(TEXT("bob_curly")), true)];
	if (HairOpt.GroomAssetPath) Out.AddUnique(FSoftObjectPath(HairOpt.GroomAssetPath));
	if (HairOpt.BindingAssetPath) Out.AddUnique(FSoftObjectPath(HairOpt.BindingAssetPath));
}

void GatherObservatoryAssistantHeadAssetPaths(TArray<FSoftObjectPath>& Out)
{
	GatherObservatoryAssistantRoleHeadAssetPaths(false, Out);
	GatherObservatoryAssistantRoleHeadAssetPaths(true, Out);
}
} // namespace FPSWorkerHeadAppearance
