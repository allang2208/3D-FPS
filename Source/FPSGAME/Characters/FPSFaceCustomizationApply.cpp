#include "FPSFaceCustomizationApply.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkinnedAssetCommon.h"
#include "GroomComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace
{
	void EnsureHeadSkinCacheEnabled(USkeletalMeshComponent* HeadMesh)
	{
		if (!HeadMesh || !HeadMesh->GetSkeletalMeshAsset()) return;
		const int32 NumLODs = FMath::Max(1, HeadMesh->GetSkeletalMeshAsset()->GetLODNum());
		bool bChanged = false;
		if (HeadMesh->SkinCacheUsage.Num() < NumLODs)
		{
			HeadMesh->SkinCacheUsage.SetNumZeroed(NumLODs);
			bChanged = true;
		}
		for (int32 Lod = 0; Lod < NumLODs; ++Lod)
		{
			if (HeadMesh->SkinCacheUsage[Lod] != ESkinCacheUsage::Enabled)
			{
				HeadMesh->SkinCacheUsage[Lod] = ESkinCacheUsage::Enabled;
				bChanged = true;
			}
		}
		if (bChanged && HeadMesh->IsRegistered())
		{
			HeadMesh->MarkRenderStateDirty();
		}
	}

	UMaterialInstanceDynamic* GetOrCreateSlotMID(UMeshComponent* Mesh, int32 SlotIndex)
	{
		if (!Mesh || SlotIndex < 0 || SlotIndex >= Mesh->GetNumMaterials()) return nullptr;
		UMaterialInterface* Current = Mesh->GetMaterial(SlotIndex);
		if (!Current) return nullptr;
		if (auto* Existing = Cast<UMaterialInstanceDynamic>(Current))
		{
			return Existing;
		}
		return Mesh->CreateAndSetMaterialInstanceDynamicFromMaterial(SlotIndex, Current);
	}

	bool MaterialHasScalarParam(UMaterialInterface* Mat, FName ParamName)
	{
		if (!Mat) return false;
		float Dummy = 0.f;
		return Mat->GetScalarParameterValue(FMaterialParameterInfo(ParamName), Dummy);
	}

	void ApplySkinParamsToMID(UMaterialInstanceDynamic* MID, float Lightness, float Warmth)
	{
		if (!MID) return;
		const float ValuePostBake = FMath::Clamp(1.0f + Lightness * 0.24f, 0.72f, 1.28f);
		const float SatPostBake = FMath::Clamp(Warmth * 0.14f - Lightness * 0.08f, -0.35f, 0.35f);
		const FLinearColor TintMult(
			FMath::Clamp(1.0f + Warmth * 0.08f, 0.85f, 1.15f),
			FMath::Clamp(1.0f + Warmth * 0.015f, 0.90f, 1.10f),
			FMath::Clamp(1.0f - Warmth * 0.08f, 0.85f, 1.15f),
			1.0f);
		MID->SetScalarParameterValue(TEXT("Basecolor Global Value Post-Bake"), ValuePostBake);
		MID->SetScalarParameterValue(TEXT("Basecolor Global Saturation Post-Bake"), SatPostBake);
		MID->SetVectorParameterValue(TEXT("Basecolor Global Multiply Post-Bake"), TintMult);
	}
}

void FPSFaceCustomizationApply::ApplyMorphTargets(USkeletalMeshComponent* HeadMesh, const FFPSFaceCustomization& InFace)
{
	if (!HeadMesh || !HeadMesh->GetSkeletalMeshAsset()) return;

	// HairStrands only reads Morph Target deformations from FGPUSkinCache (NOT bone-only ManualSkinCache).
	EnsureHeadSkinCacheEnabled(HeadMesh);

	FFPSFaceCustomization Face = InFace;
	Face.Sanitize();

	// 1. Modular regional feature morphs (mutually exclusive per region)
	for (int32 I = 1; I < FPSFaceCatalog::FaceShapeCount; ++I)
	{
		if (const TCHAR* Name = FPSFaceCatalog::FaceShapes[I].MorphName)
		{
			HeadMesh->SetMorphTarget(FName(Name), Face.FaceShapeId == I ? 1.0f : 0.0f);
		}
	}
	for (int32 I = 1; I < FPSFaceCatalog::EyeShapeCount; ++I)
	{
		if (const TCHAR* Name = FPSFaceCatalog::EyeShapes[I].MorphName)
		{
			HeadMesh->SetMorphTarget(FName(Name), Face.EyeShapeId == I ? 1.0f : 0.0f);
		}
	}
	for (int32 I = 1; I < FPSFaceCatalog::NoseShapeCount; ++I)
	{
		if (const TCHAR* Name = FPSFaceCatalog::NoseShapes[I].MorphName)
		{
			HeadMesh->SetMorphTarget(FName(Name), Face.NoseShapeId == I ? 1.0f : 0.0f);
		}
	}
	for (int32 I = 1; I < FPSFaceCatalog::MouthShapeCount; ++I)
	{
		if (const TCHAR* Name = FPSFaceCatalog::MouthShapes[I].MorphName)
		{
			HeadMesh->SetMorphTarget(FName(Name), Face.MouthShapeId == I ? 1.0f : 0.0f);
		}
	}

	// 2. 16 continuous bidirectional sculpt morphs (-1.0 .. +1.0)
	for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
	{
		const auto& Desc = FPSFaceCatalog::SculptSliders[I];
		const float Weight = static_cast<float>(Face.*(Desc.Field)) / 100.0f;
		HeadMesh->SetMorphTarget(FName(Desc.MorphName), Weight);
	}

	// Push MorphTargetCurves into ActiveMorphTargets/MorphTargetWeights immediately so non-ticking
	// preview studios and paused worlds update GPUSkinCache + bound HairStrands on the very next render.
	if (HeadMesh->IsRegistered() && !HeadMesh->IsRunningParallelEvaluation())
	{
		HeadMesh->RefreshBoneTransforms();
	}
	HeadMesh->MarkRenderDynamicDataDirty();
}

void FPSFaceCustomizationApply::ApplyHeadEquipmentMorphTargets(UMeshComponent* HeadEquipment, const FFPSFaceCustomization& InFace)
{
	USkeletalMeshComponent* Skel = Cast<USkeletalMeshComponent>(HeadEquipment);
	USkeletalMesh* Asset = Skel ? Skel->GetSkeletalMeshAsset() : nullptr;
	if (!Skel || !Asset) return;

	FFPSFaceCustomization Face = InFace;
	Face.Sanitize();

	bool bAnyApplied = false;
	for (int32 I = 1; I < FPSFaceCatalog::FaceShapeCount; ++I)
	{
		if (const TCHAR* Name = FPSFaceCatalog::FaceShapes[I].MorphName)
		{
			const FName MorphName(Name);
			if (Asset->FindMorphTarget(MorphName) != nullptr)
			{
				Skel->SetMorphTarget(MorphName, Face.FaceShapeId == I ? 1.0f : 0.0f);
				bAnyApplied = true;
			}
		}
	}
	for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
	{
		const auto& Desc = FPSFaceCatalog::SculptSliders[I];
		const FName MorphName(Desc.MorphName);
		if (Asset->FindMorphTarget(MorphName) != nullptr)
		{
			const float Weight = static_cast<float>(Face.*(Desc.Field)) / 100.0f;
			Skel->SetMorphTarget(MorphName, Weight);
			bAnyApplied = true;
		}
	}
	if (!bAnyApplied) return;

	EnsureHeadSkinCacheEnabled(Skel);
	if (Skel->IsRegistered() && !Skel->IsRunningParallelEvaluation())
	{
		Skel->RefreshBoneTransforms();
	}
	Skel->MarkRenderDynamicDataDirty();
}

void FPSFaceCustomizationApply::ApplyEyeColor(USkeletalMeshComponent* HeadMesh, const FFPSFaceCustomization& InFace)
{
	if (!HeadMesh || !HeadMesh->GetSkeletalMeshAsset()) return;

	FFPSFaceCustomization Face = InFace;
	Face.Sanitize();
	const auto& Color = FPSFaceCatalog::EyeColors[Face.EyeColorId];

	// Works seamlessly on both Jason (single mat_eye slot) and Kaitlin (dual eyeLeft_shader_shader + eyeRight_shader_shader)
	const int32 NumMats = HeadMesh->GetNumMaterials();
	for (int32 Slot = 0; Slot < NumMats; ++Slot)
	{
		UMaterialInterface* Mat = HeadMesh->GetMaterial(Slot);
		if (!Mat || !MaterialHasScalarParam(Mat, TEXT("Iris Primary Color Hue"))) continue;
		const FName SlotName = HeadMesh->GetMaterialSlotNames().IsValidIndex(Slot)
			? HeadMesh->GetMaterialSlotNames()[Slot]
			: NAME_None;
		const bool bIsKaitlinUnifiedEye = (SlotName == TEXT("eyeLeft_shader_shader") || SlotName == TEXT("eyeRight_shader_shader"));
		if (UMaterialInstanceDynamic* MID = GetOrCreateSlotMID(HeadMesh, Slot))
		{
			if (bIsKaitlinUnifiedEye)
			{
				const auto& FColor = FPSFaceCatalog::FemaleEyeColors[Face.EyeColorId];
				MID->SetScalarParameterValue(TEXT("Pupil Dilation"), 1.08f);
				MID->SetScalarParameterValue(TEXT("Iris Shadow Details Amount"), FColor.ShadowDetailsAmount);
				MID->SetVectorParameterValue(TEXT("Iris Shadow Details Color"), FColor.ShadowDetailsColor);
				MID->SetScalarParameterValue(TEXT("Iris Primary Color Hue"), FColor.PrimaryHue);
				MID->SetScalarParameterValue(TEXT("Iris Primary Color Value"), FColor.PrimaryValue);
				MID->SetScalarParameterValue(TEXT("Iris Secondary Color Hue"), FColor.SecondaryHue);
				MID->SetScalarParameterValue(TEXT("Iris Secondary Color Value"), FColor.SecondaryValue);
				MID->SetScalarParameterValue(TEXT("Iris Global Saturation"), FColor.GlobalSaturation);
				MID->SetVectorParameterValue(TEXT("Iris Color Multiply"), FColor.IrisMultiply);
			}
			else
			{
				MID->SetScalarParameterValue(TEXT("Pupil Dilation"), 0.48f);
				MID->SetScalarParameterValue(TEXT("Iris Primary Color Hue"), Color.PrimaryHue);
				MID->SetScalarParameterValue(TEXT("Iris Primary Color Value"), Color.PrimaryValue);
				MID->SetScalarParameterValue(TEXT("Iris Secondary Color Hue"), Color.SecondaryHue);
				MID->SetScalarParameterValue(TEXT("Iris Secondary Color Value"), Color.SecondaryValue);
				MID->SetScalarParameterValue(TEXT("Iris Global Saturation"), Color.GlobalSaturation);
				MID->SetVectorParameterValue(TEXT("Iris Color Multiply"), Color.IrisMultiply);
			}
		}
	}
}

void FPSFaceCustomizationApply::ApplySkinTone(USkeletalMeshComponent* HeadMesh, USkeletalMeshComponent* BodyMesh, const FFPSFaceCustomization& InFace)
{
	FFPSFaceCustomization Face = InFace;
	Face.Sanitize();

	const float Lightness = static_cast<float>(Face.SkinToneLightness) / 100.0f;
	const float Warmth = static_cast<float>(Face.SkinToneWarmth) / 100.0f;
	const bool bNeutral = (Face.SkinToneLightness == 0 && Face.SkinToneWarmth == 0);

	// Head skin (handles lambert1 on Jason AND head_LOD1/3/5to7 on Kaitlin)
	if (HeadMesh && HeadMesh->GetSkeletalMeshAsset())
	{
		const int32 NumMats = HeadMesh->GetNumMaterials();
		for (int32 Slot = 0; Slot < NumMats; ++Slot)
		{
			UMaterialInterface* Mat = HeadMesh->GetMaterial(Slot);
			if (!Mat) continue;
			if (!bNeutral || Cast<UMaterialInstanceDynamic>(Mat))
			{
				if (MaterialHasScalarParam(Mat, TEXT("Basecolor Global Value Post-Bake")))
				{
					ApplySkinParamsToMID(GetOrCreateSlotMID(HeadMesh, Slot), Lightness, Warmth);
				}
			}
		}
	}

	// Body skin (sync any slot using M_skin_unified_baked so neck seam has zero color discontinuity)
	if (BodyMesh && BodyMesh->GetSkeletalMeshAsset())
	{
		const int32 NumMats = BodyMesh->GetNumMaterials();
		for (int32 Slot = 0; Slot < NumMats; ++Slot)
		{
			UMaterialInterface* Mat = BodyMesh->GetMaterial(Slot);
			if (!Mat) continue;
			if (!bNeutral || Cast<UMaterialInstanceDynamic>(Mat))
			{
				if (MaterialHasScalarParam(Mat, TEXT("Basecolor Global Value Post-Bake")))
				{
					ApplySkinParamsToMID(GetOrCreateSlotMID(BodyMesh, Slot), Lightness, Warmth);
				}
			}
		}
	}
}

void FPSFaceCustomizationApply::ApplyHairColor(const TArray<TObjectPtr<UGroomComponent>>& Grooms, const FFPSFaceCustomization& InFace)
{
	FFPSFaceCustomization Face = InFace;
	Face.Sanitize();

	const auto& Color = FPSFaceCatalog::HairColors[Face.HairColorId];
	const float Bright = static_cast<float>(Face.HairBrightness) / 100.0f;
	const float Melanin = FMath::Clamp(Color.Melanin - Bright * 0.25f, 0.01f, 0.99f);
	const float DyeScale = 1.0f + Bright * 0.22f;
	const FLinearColor Dye(
		FMath::Clamp(Color.Dye.R * DyeScale, 0.05f, 1.35f),
		FMath::Clamp(Color.Dye.G * DyeScale, 0.05f, 1.35f),
		FMath::Clamp(Color.Dye.B * DyeScale, 0.05f, 1.35f),
		1.0f);

	for (const TObjectPtr<UGroomComponent>& Groom : Grooms)
	{
		if (!IsValid(Groom)) continue;
		const bool bIsLash = Groom->ComponentHasTag(TEXT("HeadEyelashes"));
		const bool bIsBrow = Groom->ComponentHasTag(TEXT("HeadEyebrows"));
		const bool bIsBeard = Groom->ComponentHasTag(TEXT("HeadBeard"));

		// Keep eyelashes crisp matte dark; lift dark eyebrow contrast so fine female brows read clearly on fair skin
		// while silver/blonde hair retains refined cool-ash / taupe brows; tame Spec/TRT/Variation to eliminate front glare.
		const bool bIsCoolSilver = !bIsLash && Color.Redness <= 0.04f && Melanin <= 0.45f;
		const float BrowMelanin = (Melanin >= 0.65f)
			? FMath::Clamp(Melanin + 0.06f, 0.85f, 0.98f)
			: FMath::Max(Melanin + 0.30f, 0.72f);
		const float EffMelanin = bIsLash ? 0.97f : (bIsBrow ? BrowMelanin : (bIsBeard ? FMath::Max(Melanin, bIsCoolSilver ? 0.56f : 0.68f) : Melanin));
		const float EffRedness = bIsLash ? 0.03f : (bIsBrow ? FMath::Min(Color.Redness, 0.14f) : Color.Redness);
		const FLinearColor EffDye = bIsLash ? FLinearColor(0.92f, 0.92f, 0.92f, 0.0f) : FLinearColor(Dye.R, Dye.G, Dye.B, 0.0f);

		const float HairRough = bIsLash ? 0.68f : (bIsBrow ? 0.58f : (bIsBeard ? 0.56f : 0.48f));
		const float OverallRough = bIsLash ? 0.70f : (bIsBrow ? 0.60f : (bIsBeard ? 0.58f : 0.54f));
		const float Spec0 = bIsLash ? 0.05f : (bIsBrow ? 0.06f : (bIsBeard ? 0.16f : 0.18f));
		const float Spec1 = bIsLash ? 0.08f : (bIsBrow ? 0.09f : (bIsBeard ? 0.24f : 0.24f));
		const float SpecFront = bIsLash ? 0.04f : (bIsBrow ? 0.05f : (bIsBeard ? 0.14f : 0.14f));
		const float SpecEdge = bIsLash ? 0.05f : (bIsBrow ? 0.06f : (bIsBeard ? 0.18f : 0.18f));
		const float RInt = bIsLash ? 0.02f : (bIsBrow ? 0.02f : (bIsBeard ? 0.06f : 0.05f));
		const float TRTInt = (bIsLash || bIsBrow) ? 0.01f : (bIsBeard ? 0.03f : 0.035f);
		const float VarFine = (bIsLash || bIsBrow) ? 0.10f : 0.14f;
		const float VarRough = (bIsLash || bIsBrow) ? 0.08f : 0.09f;

		const float DesatVal = bIsBrow
			? (bIsCoolSilver ? 0.85f : 0.10f)
			: (bIsCoolSilver ? 0.88f : 0.18f);

		const int32 NumMats = Groom->GetNumMaterials();
		for (int32 Slot = 0; Slot < NumMats; ++Slot)
		{
			if (UMaterialInstanceDynamic* MID = GetOrCreateSlotMID(Groom.Get(), Slot))
			{
				MID->SetScalarParameterValue(TEXT("hairMelanin"), EffMelanin);
				MID->SetScalarParameterValue(TEXT("hairRedness"), EffRedness);
				MID->SetScalarParameterValue(TEXT("MelaninVariationFine"), VarFine);
				MID->SetScalarParameterValue(TEXT("MelaninVariationRough"), VarRough);
				MID->SetScalarParameterValue(TEXT("Desat"), DesatVal);
				MID->SetScalarParameterValue(TEXT("HairRoughness"), HairRough);
				MID->SetScalarParameterValue(TEXT("RoughnessOverall"), OverallRough);
				MID->SetScalarParameterValue(TEXT("Spec0"), Spec0);
				MID->SetScalarParameterValue(TEXT("Spec1"), Spec1);
				MID->SetScalarParameterValue(TEXT("SpecFront"), SpecFront);
				MID->SetScalarParameterValue(TEXT("SpecEdge"), SpecEdge);
				MID->SetScalarParameterValue(TEXT("RIntensity"), RInt);
				MID->SetScalarParameterValue(TEXT("TRTIntensity"), TRTInt);
				MID->SetScalarParameterValue(TEXT("OmbreMelanin"), EffMelanin);
				MID->SetScalarParameterValue(TEXT("HighlightsMelanin"), EffMelanin);
				MID->SetScalarParameterValue(TEXT("RegionMelanin"), EffMelanin);
				MID->SetScalarParameterValue(TEXT("Ombre"), 0.0f);
				MID->SetScalarParameterValue(TEXT("Highlights"), 0.0f);
				MID->SetScalarParameterValue(TEXT("Region"), 0.0f);
				MID->SetScalarParameterValue(TEXT("WhiteAmount"), 0.0f);
				MID->SetVectorParameterValue(TEXT("hairDye"), EffDye);
				MID->SetVectorParameterValue(TEXT("OmbrehairDye"), EffDye);
				MID->SetVectorParameterValue(TEXT("HighlightshairDye"), EffDye);
				MID->SetVectorParameterValue(TEXT("RegionhairDye"), EffDye);
				MID->SetVectorParameterValue(TEXT("PaintColor"), EffDye);
			}
		}
	}
}

void FPSFaceCustomizationApply::ApplyAll(
	USkeletalMeshComponent* HeadMesh,
	USkeletalMeshComponent* BodyMesh,
	const TArray<TObjectPtr<UGroomComponent>>& Grooms,
	const FFPSFaceCustomization& Face)
{
	ApplyMorphTargets(HeadMesh, Face);
	ApplyEyeColor(HeadMesh, Face);
	ApplySkinTone(HeadMesh, BodyMesh, Face);
	ApplyHairColor(Grooms, Face);
}

namespace FPSFaceCatalog
{
	const FPresetCombo& GetPreset(int32 Index)
	{
		static const FPresetCombo Presets[PresetCount] = {
			[] {
				FPresetCombo P;
				P.Name = TEXT("原版 Jason");
				P.Tagline = TEXT("经典东亚均衡脸型");
				P.HairId = TEXT("curly_fade");
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("清秀少年");
				P.Tagline = TEXT("瓜子脸 · 杏眼 · 斜分碎发");
				P.HairId = TEXT("side_swept");
				P.Face.FaceShapeId = 1; P.Face.EyeShapeId = 2; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 2;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 0; P.Face.HairColorId = 0; P.Face.EyeColorId = 0;
				P.Face.JawWidth = -20; P.Face.CheekFullness = -15; P.Face.SkinToneLightness = 22;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("俊朗主力");
				P.Tagline = TEXT("窄颌剑眉 · 精致高鼻 · 浅胡茬");
				P.HairId = TEXT("swept_up");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 3; P.Face.BeardStyleId = 1; P.Face.HairColorId = 1; P.Face.EyeColorId = 1;
				P.Face.BrowDepth = 20; P.Face.SkinToneLightness = 10;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("冷峻银狼");
				P.Tagline = TEXT("冷银长发 · 断眉冰瞳");
				P.HairId = TEXT("layered");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 5; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 4; P.Face.BeardStyleId = 1; P.Face.HairColorId = 5; P.Face.EyeColorId = 6;
				P.Face.JawWidth = -18; P.Face.CheekFullness = -24; P.Face.EyeTilt = 28; P.Face.BrowDepth = 28;
				P.Face.SkinToneLightness = 14; P.Face.SkinToneWarmth = -8;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("精英战术");
				P.Tagline = TEXT("棱角方颌 · 利落短发 · 浓胡茬");
				P.HairId = TEXT("clean");
				P.Face.FaceShapeId = 4; P.Face.EyeShapeId = 5; P.Face.NoseShapeId = 5; P.Face.MouthShapeId = 5;
				P.Face.EyebrowStyleId = 2; P.Face.BeardStyleId = 2; P.Face.HairColorId = 1; P.Face.EyeColorId = 3;
				P.Face.JawWidth = 15; P.Face.BrowDepth = 18;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("沧桑硬汉");
				P.Tagline = TEXT("宽颌鹰眼 · 硬汉寸头 · 络腮胡");
				P.HairId = TEXT("buzz_cut");
				P.Face.FaceShapeId = 5; P.Face.EyeShapeId = 6; P.Face.NoseShapeId = 6; P.Face.MouthShapeId = 5;
				P.Face.EyebrowStyleId = 2; P.Face.BeardStyleId = 4; P.Face.HairColorId = 0; P.Face.EyeColorId = 2;
				P.Face.JawWidth = 22; P.Face.BrowDepth = 38; P.Face.SkinToneLightness = -20; P.Face.SkinToneWarmth = 16;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("温润书生");
				P.Tagline = TEXT("清秀瓜子 · 星眸温润 · 自然蓬松黑发");
				P.HairId = TEXT("casual");
				P.Face.FaceShapeId = 1; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 2;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 0; P.Face.HairColorId = 0; P.Face.EyeColorId = 0;
				P.Face.HairBrightness = 12;
				P.Face.JawWidth = -18; P.Face.ChinShape = -8; P.Face.CheekFullness = -8; P.Face.NoseHeight = 12; P.Face.NoseWidth = -10; P.Face.EyeTilt = 4;
				P.Face.SkinToneLightness = 16; P.Face.SkinToneWarmth = 0;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("桀骜浪客");
				P.Tagline = TEXT("俊朗窄颌 · 锐利丹凤 · 墨黑凌乱微卷");
				P.HairId = TEXT("messy");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 5; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 3; P.Face.BeardStyleId = 0; P.Face.HairColorId = 0; P.Face.EyeColorId = 2;
				P.Face.JawWidth = -14; P.Face.ChinShape = -8; P.Face.CheekFullness = -10; P.Face.EyeTilt = 16; P.Face.BrowDepth = 14; P.Face.NoseHeight = 14; P.Face.MouthWidth = 6;
				P.Face.SkinToneLightness = 10; P.Face.SkinToneWarmth = -4;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("优雅绅士");
				P.Tagline = TEXT("棱角方颌 · 星眸剑眼 · 深褐背头浅胡茬");
				P.HairId = TEXT("slick_back");
				P.Face.FaceShapeId = 4; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 5; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 3; P.Face.BeardStyleId = 1; P.Face.HairColorId = 1; P.Face.EyeColorId = 2;
				P.Face.HairBrightness = -36;
				P.Face.JawWidth = 6; P.Face.ChinShape = 10; P.Face.CheekFullness = -8; P.Face.BrowDepth = 16; P.Face.NoseHeight = 14;
				P.Face.SkinToneLightness = 4; P.Face.SkinToneWarmth = 2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("金发游侠");
				P.Tagline = TEXT("俊朗剑目 · 森林绿眸 · 亚麻金自然蓬松");
				P.HairId = TEXT("casual");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 3; P.Face.BeardStyleId = 0; P.Face.HairColorId = 3; P.Face.EyeColorId = 5;
				P.Face.HairBrightness = -10;
				P.Face.JawWidth = -16; P.Face.ChinShape = -6; P.Face.CheekFullness = -18; P.Face.BrowDepth = 20; P.Face.NoseHeight = 18; P.Face.NoseWidth = -10; P.Face.EyeTilt = 10;
				P.Face.SkinToneLightness = 16; P.Face.SkinToneWarmth = -2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("黑发剑客");
				P.Tagline = TEXT("窄颌薄唇 · 暗金丹凤 · 墨黑中长层次");
				P.HairId = TEXT("layered");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 5; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 3; P.Face.BeardStyleId = 0; P.Face.HairColorId = 0; P.Face.EyeColorId = 7;
				P.Face.HairBrightness = 6;
				P.Face.JawWidth = -18; P.Face.ChinShape = -14; P.Face.ChinLength = 4; P.Face.CheekFullness = -14; P.Face.EyeTilt = 20; P.Face.EyeHeight = 6; P.Face.NoseHeight = 16; P.Face.LipThickness = -8;
				P.Face.SkinToneLightness = 18; P.Face.SkinToneWarmth = -6;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("诡谲赏金");
				P.Tagline = TEXT("墨黑背头 · 断眉冷瞳 · 雅痞山羊胡");
				P.HairId = TEXT("slick_back");
				P.Face.FaceShapeId = 4; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 4; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 4; P.Face.BeardStyleId = 3; P.Face.HairColorId = 0; P.Face.EyeColorId = 3;
				P.Face.HairBrightness = 4;
				P.Face.JawWidth = -6; P.Face.CheekHeight = 12; P.Face.CheekFullness = -10; P.Face.BrowDepth = 22; P.Face.EyeTilt = 12;
				P.Face.SkinToneLightness = -4; P.Face.SkinToneWarmth = 4;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("赤焰骑士");
				P.Tagline = TEXT("英挺轮廓 · 深海蓝瞳 · 酒红微卷浓胡茬");
				P.HairId = TEXT("messy");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 5; P.Face.MouthShapeId = 4;
				P.Face.EyebrowStyleId = 2; P.Face.BeardStyleId = 2; P.Face.HairColorId = 6; P.Face.EyeColorId = 4;
				P.Face.HairBrightness = -22;
				P.Face.JawWidth = 10; P.Face.ChinShape = 12; P.Face.BrowDepth = 22; P.Face.NoseHeight = 18;
				P.Face.SkinToneLightness = 4; P.Face.SkinToneWarmth = 4;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("北境战斧");
				P.Tagline = TEXT("硬朗宽颌 · 冷峻鹰眼 · 深栗长发大胡子");
				P.HairId = TEXT("layered");
				P.Face.FaceShapeId = 5; P.Face.EyeShapeId = 6; P.Face.NoseShapeId = 5; P.Face.MouthShapeId = 5;
				P.Face.EyebrowStyleId = 2; P.Face.BeardStyleId = 5; P.Face.HairColorId = 2; P.Face.EyeColorId = 3;
				P.Face.HairBrightness = -28;
				P.Face.JawWidth = 18; P.Face.CheekWidth = 12; P.Face.BrowDepth = 32; P.Face.ForeheadWidth = 10;
				P.Face.SkinToneLightness = -14; P.Face.SkinToneWarmth = 10;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("铁血拳王");
				P.Tagline = TEXT("硬派光头 · 暖琥珀瞳 · 古铜方颌山羊胡");
				P.HairId = TEXT("bald");
				P.Face.FaceShapeId = 5; P.Face.EyeShapeId = 5; P.Face.NoseShapeId = 6; P.Face.MouthShapeId = 5;
				P.Face.EyebrowStyleId = 2; P.Face.BeardStyleId = 3; P.Face.HairColorId = 0; P.Face.EyeColorId = 1;
				P.Face.JawWidth = 16; P.Face.ChinShape = 18; P.Face.CheekWidth = 8; P.Face.CheekFullness = -6; P.Face.BrowDepth = 28; P.Face.NoseHeight = 10; P.Face.MouthWidth = 6;
				P.Face.SkinToneLightness = -24; P.Face.SkinToneWarmth = 14;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("白霜指挥");
				P.Tagline = TEXT("威严方颌 · 深海蓝瞳 · 银灰背头络腮胡");
				P.HairId = TEXT("slick_back");
				P.Face.FaceShapeId = 4; P.Face.EyeShapeId = 6; P.Face.NoseShapeId = 5; P.Face.MouthShapeId = 5;
				P.Face.EyebrowStyleId = 2; P.Face.BeardStyleId = 4; P.Face.HairColorId = 5; P.Face.EyeColorId = 4;
				P.Face.JawWidth = 14; P.Face.ChinShape = 14; P.Face.CheekFullness = -10; P.Face.BrowDepth = 26; P.Face.NoseHeight = 12;
				P.Face.SkinToneLightness = 2; P.Face.SkinToneWarmth = -6;
				return P;
			}(),
		};
		return Presets[FMath::Clamp(Index, 0, PresetCount - 1)];
	}

	// v6 calibrated female presets (golden-ratio EyeSpacing -44..-48, balanced EyeTilt -16..-38, refined contours & petite lips)
	const FPresetCombo& GetFemalePreset(int32 Index)
	{
		static const FPresetCombo Presets[PresetCount] = {
			[] {
				FPresetCombo P;
				P.Name = TEXT("原版 Kaitlin");
				P.Tagline = TEXT("经典清丽自然颜 · 直长发");
				P.HairId = TEXT("long_straight");
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("清纯初恋");
				P.Tagline = TEXT("柔美心形 · 清澈明眸 · 齐刘海长发");
				P.HairId = TEXT("long_bangs");
				P.Face.FaceShapeId = 5; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 3; P.Face.BeardStyleId = 1; P.Face.HairColorId = 1; P.Face.EyeColorId = 1;
				P.Face.HairBrightness = 8;
				P.Face.EyeSpacing = -48; P.Face.EyeTilt = -36;
				P.Face.JawWidth = -44; P.Face.CheekWidth = -34; P.Face.ChinLength = -24; P.Face.ChinShape = -18;
				P.Face.CheekFullness = 8; P.Face.NoseWidth = -12;
				P.Face.MouthWidth = -32; P.Face.LipThickness = -30;
				P.Face.SkinToneLightness = 22; P.Face.SkinToneWarmth = -2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("清冷御姐");
				P.Tagline = TEXT("立体精致 · 冷灰杏眸 · 俐落波波");
				P.HairId = TEXT("bob_straight");
				P.Face.FaceShapeId = 3; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 4;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 0; P.Face.HairColorId = 0; P.Face.EyeColorId = 3;
				P.Face.HairBrightness = 6;
				P.Face.EyeSpacing = -44; P.Face.EyeTilt = -18;
				P.Face.JawWidth = -48; P.Face.CheekWidth = -34; P.Face.ChinLength = -30; P.Face.ChinShape = -16;
				P.Face.CheekFullness = -8; P.Face.NoseHeight = 10; P.Face.NoseWidth = -12;
				P.Face.MouthWidth = -36; P.Face.LipThickness = -38;
				P.Face.SkinToneLightness = 20; P.Face.SkinToneWarmth = -6;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("银发女武神");
				P.Tagline = TEXT("冷银编发盘髻 · 深邃冰瞳");
				P.HairId = TEXT("updo_braids");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 1; P.Face.HairColorId = 5; P.Face.EyeColorId = 6;
				P.Face.HairBrightness = 4;
				P.Face.EyeSpacing = -46; P.Face.EyeTilt = -24;
				P.Face.JawWidth = -38; P.Face.CheekWidth = -28; P.Face.ChinLength = -32; P.Face.ChinShape = -12;
				P.Face.BrowDepth = 10; P.Face.NoseHeight = 12;
				P.Face.MouthWidth = -32; P.Face.LipThickness = -32;
				P.Face.SkinToneLightness = 22; P.Face.SkinToneWarmth = -10;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("法式优雅");
				P.Tagline = TEXT("柔润鹅蛋 · 法式微卷 · 翠绿深眸");
				P.HairId = TEXT("bob_curly");
				P.Face.FaceShapeId = 0; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 2; P.Face.HairColorId = 2; P.Face.EyeColorId = 5;
				P.Face.HairBrightness = 8;
				P.Face.EyeSpacing = -44; P.Face.EyeTilt = -28;
				P.Face.JawWidth = -28; P.Face.CheekWidth = -24; P.Face.ChinLength = -24; P.Face.ChinShape = 10;
				P.Face.CheekFullness = 12;
				P.Face.MouthWidth = -44; P.Face.LipThickness = -44;
				P.Face.SkinToneLightness = 14; P.Face.SkinToneWarmth = 2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("飒爽特工");
				P.Tagline = TEXT("英气明眸 · 气质低马尾 · 酒红暗金");
				P.HairId = TEXT("low_ponytail");
				P.Face.FaceShapeId = 3; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 6;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 1; P.Face.HairColorId = 6; P.Face.EyeColorId = 7;
				P.Face.HairBrightness = -8;
				P.Face.EyeSpacing = -44; P.Face.EyeTilt = -16;
				P.Face.JawWidth = -48; P.Face.CheekWidth = -34; P.Face.ChinLength = -28; P.Face.ChinShape = -14;
				P.Face.BrowDepth = 12; P.Face.NoseHeight = 12; P.Face.NoseWidth = -12;
				P.Face.MouthWidth = -38; P.Face.LipThickness = -38;
				P.Face.SkinToneLightness = 10; P.Face.SkinToneWarmth = 2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("典雅名媛");
				P.Tagline = TEXT("柔润鹅蛋 · 温润榛眸 · 深褐高雅盘发");
				P.HairId = TEXT("updo_bun");
				P.Face.FaceShapeId = 0; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 1; P.Face.HairColorId = 1; P.Face.EyeColorId = 2;
				P.Face.HairBrightness = 12;
				P.Face.EyeSpacing = -48; P.Face.EyeTilt = -34;
				P.Face.JawWidth = -26; P.Face.CheekWidth = -22; P.Face.ChinLength = -26; P.Face.ChinShape = 12;
				P.Face.CheekFullness = 14; P.Face.NoseHeight = 8;
				P.Face.MouthWidth = -32; P.Face.LipThickness = -30;
				P.Face.SkinToneLightness = 20; P.Face.SkinToneWarmth = -2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("元气双丸");
				P.Tagline = TEXT("甜美心形 · 清澈鹿眼 · 深褐元气双丸子");
				P.HairId = TEXT("updo_buns");
				P.Face.FaceShapeId = 5; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 2;
				P.Face.EyebrowStyleId = 3; P.Face.BeardStyleId = 0; P.Face.HairColorId = 1; P.Face.EyeColorId = 1;
				P.Face.HairBrightness = -6;
				P.Face.EyeSpacing = -46; P.Face.EyeTilt = -30;
				P.Face.JawWidth = -52; P.Face.CheekWidth = -40; P.Face.ChinLength = -28; P.Face.ChinShape = -14;
				P.Face.CheekFullness = 4; P.Face.ForeheadWidth = -22; P.Face.NoseLength = -14; P.Face.NoseWidth = -12;
				P.Face.MouthWidth = -34; P.Face.LipThickness = -30;
				P.Face.SkinToneLightness = 24; P.Face.SkinToneWarmth = -2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("甜酷波波");
				P.Tagline = TEXT("甜美心形 · 冷灰蓝瞳 · 炭蓝刘海波波头");
				P.HairId = TEXT("bob_bangs");
				P.Face.FaceShapeId = 5; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 4; P.Face.BeardStyleId = 1; P.Face.HairColorId = 7; P.Face.EyeColorId = 3;
				P.Face.HairBrightness = -14;
				P.Face.EyeSpacing = -46; P.Face.EyeTilt = -30;
				P.Face.JawWidth = -48; P.Face.CheekWidth = -36; P.Face.ChinLength = -24; P.Face.ChinShape = -18;
				P.Face.CheekFullness = 6; P.Face.NoseLength = -10;
				P.Face.MouthWidth = -34; P.Face.LipThickness = -30;
				P.Face.SkinToneLightness = 22; P.Face.SkinToneWarmth = -6;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("飒爽短发");
				P.Tagline = TEXT("清冷瓜子 · 灵动魅眸 · 墨黑利落短发");
				P.HairId = TEXT("pixie");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 4;
				P.Face.EyebrowStyleId = 4; P.Face.BeardStyleId = 1; P.Face.HairColorId = 0; P.Face.EyeColorId = 2;
				P.Face.HairBrightness = 12;
				P.Face.EyeSpacing = -44; P.Face.EyeTilt = -20;
				P.Face.JawWidth = -40; P.Face.CheekWidth = -30; P.Face.ChinLength = -32; P.Face.ChinShape = -10;
				P.Face.CheekFullness = -6; P.Face.NoseHeight = 10; P.Face.NoseWidth = -10;
				P.Face.MouthWidth = -36; P.Face.LipThickness = -36;
				P.Face.SkinToneLightness = 14; P.Face.SkinToneWarmth = 0;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("金发精灵");
				P.Tagline = TEXT("精致鹅蛋 · 翡翠明眸 · 浅金流光直长发");
				P.HairId = TEXT("long_straight");
				P.Face.FaceShapeId = 0; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 1; P.Face.HairColorId = 3; P.Face.EyeColorId = 5;
				P.Face.HairBrightness = 28;
				P.Face.EyeSpacing = -48; P.Face.EyeTilt = -32;
				P.Face.JawWidth = -28; P.Face.CheekWidth = -24; P.Face.ChinLength = -28; P.Face.ChinShape = 6;
				P.Face.CheekFullness = 10; P.Face.NoseHeight = 8; P.Face.NoseWidth = -14;
				P.Face.MouthWidth = -34; P.Face.LipThickness = -32;
				P.Face.SkinToneLightness = 24; P.Face.SkinToneWarmth = -4;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("柔雾温婉");
				P.Tagline = TEXT("柔美杏眼 · 樱桃小口 · 冷灰棕低马尾");
				P.HairId = TEXT("low_ponytail");
				P.Face.FaceShapeId = 0; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 2; P.Face.MouthShapeId = 2;
				P.Face.EyebrowStyleId = 0; P.Face.BeardStyleId = 2; P.Face.HairColorId = 4; P.Face.EyeColorId = 0;
				P.Face.HairBrightness = 14;
				P.Face.EyeSpacing = -48; P.Face.EyeTilt = -38;
				P.Face.JawWidth = -26; P.Face.CheekWidth = -24; P.Face.ChinLength = -24; P.Face.ChinShape = 10;
				P.Face.CheekFullness = 14; P.Face.NoseLength = -10;
				P.Face.MouthWidth = -34; P.Face.LipThickness = -30;
				P.Face.SkinToneLightness = 18; P.Face.SkinToneWarmth = 0;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("魅影红颜");
				P.Tagline = TEXT("清冷瓜子 · 暗金明眸 · 酒红齐刘海长发");
				P.HairId = TEXT("long_bangs");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 0; P.Face.HairColorId = 6; P.Face.EyeColorId = 7;
				P.Face.HairBrightness = -10;
				P.Face.EyeSpacing = -44; P.Face.EyeTilt = -22;
				P.Face.JawWidth = -42; P.Face.CheekWidth = -32; P.Face.ChinLength = -32; P.Face.ChinShape = -10;
				P.Face.CheekFullness = -6;
				P.Face.MouthWidth = -44; P.Face.LipThickness = -44;
				P.Face.SkinToneLightness = 20; P.Face.SkinToneWarmth = -2;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("阳光旅者");
				P.Tagline = TEXT("健康小麦 · 暖琥珀瞳 · 暖栗法式微卷");
				P.HairId = TEXT("bob_curly");
				P.Face.FaceShapeId = 5; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 1; P.Face.MouthShapeId = 6;
				P.Face.EyebrowStyleId = 4; P.Face.BeardStyleId = 2; P.Face.HairColorId = 2; P.Face.EyeColorId = 1;
				P.Face.HairBrightness = 16;
				P.Face.EyeSpacing = -46; P.Face.EyeTilt = -32;
				P.Face.JawWidth = -46; P.Face.CheekWidth = -34; P.Face.ChinLength = -24; P.Face.ChinShape = -14;
				P.Face.CheekFullness = 8; P.Face.NoseWidth = -22; P.Face.NoseHeight = 8;
				P.Face.MouthWidth = -38; P.Face.LipThickness = -38;
				P.Face.SkinToneLightness = -28; P.Face.SkinToneWarmth = 12;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("冰霜女爵");
				P.Tagline = TEXT("冷瓷瓜子 · 冷灰蓝瞳 · 银灰高雅盘发");
				P.HairId = TEXT("updo_bun");
				P.Face.FaceShapeId = 2; P.Face.EyeShapeId = 3; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 1;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 1; P.Face.HairColorId = 5; P.Face.EyeColorId = 3;
				P.Face.HairBrightness = 6;
				P.Face.EyeSpacing = -44; P.Face.EyeTilt = -24;
				P.Face.JawWidth = -40; P.Face.CheekWidth = -30; P.Face.ChinLength = -32; P.Face.ChinShape = -10;
				P.Face.CheekFullness = -4; P.Face.BrowDepth = 8; P.Face.NoseHeight = 10;
				P.Face.MouthWidth = -34; P.Face.LipThickness = -32;
				P.Face.SkinToneLightness = 24; P.Face.SkinToneWarmth = -10;
				return P;
			}(),
			[] {
				FPresetCombo P;
				P.Name = TEXT("异域玫瑰");
				P.Tagline = TEXT("暖铜深邃 · 翡翠明眸 · 墨黑俐落直波波");
				P.HairId = TEXT("bob_straight");
				P.Face.FaceShapeId = 3; P.Face.EyeShapeId = 4; P.Face.NoseShapeId = 3; P.Face.MouthShapeId = 3;
				P.Face.EyebrowStyleId = 1; P.Face.BeardStyleId = 0; P.Face.HairColorId = 0; P.Face.EyeColorId = 5;
				P.Face.HairBrightness = 10;
				P.Face.EyeSpacing = -44; P.Face.EyeTilt = -24;
				P.Face.JawWidth = -48; P.Face.CheekWidth = -34; P.Face.ChinLength = -28; P.Face.ChinShape = -14;
				P.Face.BrowDepth = 8;
				P.Face.MouthWidth = -44; P.Face.LipThickness = -44;
				P.Face.SkinToneLightness = -36; P.Face.SkinToneWarmth = 16;
				return P;
			}(),
		};
		return Presets[FMath::Clamp(Index, 0, PresetCount - 1)];
	}
}
