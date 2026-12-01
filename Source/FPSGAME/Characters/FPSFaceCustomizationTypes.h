#pragma once

#include "CoreMinimal.h"
#include "FPSFaceCustomizationTypes.generated.h"

/**
 * Modular male face customization parameters (Jason).
 * All-zero default matches original unmodified SKM_Jason_head so legacy saves stay 100% compatible.
 */
USTRUCT(BlueprintType)
struct FPSGAME_API FFPSFaceCustomization
{
	GENERATED_BODY()

	// Modular MetaHuman feature indices (0 = Original Jason base)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 FaceShapeId = 0;   // 0..6
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 EyeShapeId = 0;    // 0..6
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 NoseShapeId = 0;   // 0..6
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 MouthShapeId = 0;  // 0..6

	// Facial hair & color palette indices
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 EyebrowStyleId = 0; // 0..4
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 BeardStyleId = 0;   // 0..5
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 HairColorId = 0;    // 0..7
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Face") uint8 EyeColorId = 0;     // 0..7

	// 16 continuous bidirectional sculpt sliders (-100..+100 -> -1.0..+1.0)
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 JawWidth = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 ChinLength = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 ChinShape = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 CheekWidth = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 CheekHeight = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 CheekFullness = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 ForeheadWidth = 0;

	UPROPERTY(EditAnywhere, Category="Sculpt") int8 EyeSpacing = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 EyeHeight = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 EyeTilt = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 BrowDepth = 0;

	UPROPERTY(EditAnywhere, Category="Sculpt") int8 NoseHeight = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 NoseWidth = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 NoseLength = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 MouthWidth = 0;
	UPROPERTY(EditAnywhere, Category="Sculpt") int8 LipThickness = 0;

	// Skin & hair tone micro-adjustments (-100..+100)
	UPROPERTY(EditAnywhere, Category="Tone") int8 SkinToneLightness = 0;
	UPROPERTY(EditAnywhere, Category="Tone") int8 SkinToneWarmth = 0;
	UPROPERTY(EditAnywhere, Category="Tone") int8 HairBrightness = 0;

	void Sanitize()
	{
		FaceShapeId = FMath::Min<uint8>(FaceShapeId, 6);
		EyeShapeId = FMath::Min<uint8>(EyeShapeId, 6);
		NoseShapeId = FMath::Min<uint8>(NoseShapeId, 6);
		MouthShapeId = FMath::Min<uint8>(MouthShapeId, 6);
		EyebrowStyleId = FMath::Min<uint8>(EyebrowStyleId, 4);
		BeardStyleId = FMath::Min<uint8>(BeardStyleId, 5);
		HairColorId = FMath::Min<uint8>(HairColorId, 7);
		EyeColorId = FMath::Min<uint8>(EyeColorId, 7);

		auto ClampSlider = [](int8& V) { V = static_cast<int8>(FMath::Clamp<int32>(V, -100, 100)); };
		ClampSlider(JawWidth);
		ClampSlider(ChinLength);
		ClampSlider(ChinShape);
		ClampSlider(CheekWidth);
		ClampSlider(CheekHeight);
		ClampSlider(CheekFullness);
		ClampSlider(ForeheadWidth);
		ClampSlider(EyeSpacing);
		ClampSlider(EyeHeight);
		ClampSlider(EyeTilt);
		ClampSlider(BrowDepth);
		ClampSlider(NoseHeight);
		ClampSlider(NoseWidth);
		ClampSlider(NoseLength);
		ClampSlider(MouthWidth);
		ClampSlider(LipThickness);
		ClampSlider(SkinToneLightness);
		ClampSlider(SkinToneWarmth);
		ClampSlider(HairBrightness);
	}

	bool operator==(const FFPSFaceCustomization& O) const
	{
		return FaceShapeId == O.FaceShapeId && EyeShapeId == O.EyeShapeId && NoseShapeId == O.NoseShapeId
			&& MouthShapeId == O.MouthShapeId && EyebrowStyleId == O.EyebrowStyleId && BeardStyleId == O.BeardStyleId
			&& HairColorId == O.HairColorId && EyeColorId == O.EyeColorId
			&& JawWidth == O.JawWidth && ChinLength == O.ChinLength && ChinShape == O.ChinShape
			&& CheekWidth == O.CheekWidth && CheekHeight == O.CheekHeight && CheekFullness == O.CheekFullness
			&& ForeheadWidth == O.ForeheadWidth
			&& EyeSpacing == O.EyeSpacing && EyeHeight == O.EyeHeight && EyeTilt == O.EyeTilt && BrowDepth == O.BrowDepth
			&& NoseHeight == O.NoseHeight && NoseWidth == O.NoseWidth && NoseLength == O.NoseLength
			&& MouthWidth == O.MouthWidth && LipThickness == O.LipThickness
			&& SkinToneLightness == O.SkinToneLightness && SkinToneWarmth == O.SkinToneWarmth
			&& HairBrightness == O.HairBrightness;
	}

	bool operator!=(const FFPSFaceCustomization& O) const { return !(*this == O); }

	bool IsDefault() const { return *this == FFPSFaceCustomization(); }
};

namespace FPSFaceCatalog
{
	inline constexpr int32 FaceShapeCount = 7;
	inline constexpr int32 EyeShapeCount = 7;
	inline constexpr int32 NoseShapeCount = 7;
	inline constexpr int32 MouthShapeCount = 7;
	inline constexpr int32 HairStyleCount = 10;
	inline constexpr int32 EyebrowStyleCount = 5;
	inline constexpr int32 BeardStyleCount = 6;
	inline constexpr int32 HairColorCount = 8;
	inline constexpr int32 EyeColorCount = 8;
	inline constexpr int32 PresetCount = 16;

	inline const TCHAR* MaleBodyMeshPath =
		TEXT("/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base.SK_Jason_Base");
	inline const TCHAR* CustomizableHeadMeshPath =
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/SKM_Jason_head_Customizable.SKM_Jason_head_Customizable");
	inline const TCHAR* FaceMaterialPath =
		TEXT("/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/MI_Jason_FullFace.MI_Jason_FullFace");
	inline const TCHAR* EyeMaterialPath =
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Materials/MI_MFC_Eye.MI_MFC_Eye");
	inline const TCHAR* HairMaterialPath =
		TEXT("/Game/AsianMale_Jason/Demo/MetaHumans/Common/Materials/MI_Hair.MI_Hair");
	inline const TCHAR* EyelashGroomPath =
		TEXT("/Game/AsianMale_Jason/Character/Grooms/GA_Eyelashes_S_Sparse_Jason.GA_Eyelashes_S_Sparse_Jason");
	inline const TCHAR* EyelashBindingPath =
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Eyelashes_default.GB_MFC_Eyelashes_default");

	// Female (Kaitlin) self-contained customizable head, body, eye & hair material paths
	inline const TCHAR* FemaleBodyMeshPath =
		TEXT("/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base.SK_Kaitlin_Base");
	inline const TCHAR* FemaleCustomizableHeadMeshPath =
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/SKM_Kaitlin_head_Customizable.SKM_Kaitlin_head_Customizable");
	inline const TCHAR* FemaleEyeLMaterialPath =
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Materials/MI_FFC_EyeL.MI_FFC_EyeL");
	inline const TCHAR* FemaleEyeRMaterialPath =
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Materials/MI_FFC_EyeR.MI_FFC_EyeR");
	inline const TCHAR* FemaleHairMaterialPath =
		TEXT("/Game/Characters/KaitlinPlayer20261023/Native/Common/Materials/MI_Hair.MI_Hair");

	inline bool IsFemaleHead(FName HeadId) { return HeadId == TEXT("kaitlin"); }
	inline bool IsCustomizableHead(FName HeadId) { return HeadId == TEXT("jason") || HeadId == TEXT("kaitlin"); }
	inline FName DefaultHairIdFor(bool bFemale) { return bFemale ? FName(TEXT("long_straight")) : FName(TEXT("curly_fade")); }
	inline const TCHAR* CustomizableHeadMeshPathFor(bool bFemale) { return bFemale ? FemaleCustomizableHeadMeshPath : CustomizableHeadMeshPath; }
	inline const TCHAR* BodyMeshPathFor(bool bFemale) { return bFemale ? FemaleBodyMeshPath : MaleBodyMeshPath; }
	inline const TCHAR* HairMaterialPathFor(bool bFemale) { return bFemale ? FemaleHairMaterialPath : HairMaterialPath; }

	struct FMorphOption
	{
		uint8 Id;
		const TCHAR* Label;
		const TCHAR* MorphName; // nullptr for id 0 (base Jason)
	};

	inline const FMorphOption FaceShapes[FaceShapeCount] = {
		{0, TEXT("原版轮廓"), nullptr},
		{1, TEXT("清秀瓜子"), TEXT("MFC_Face_1")},
		{2, TEXT("俊朗窄颌"), TEXT("MFC_Face_2")},
		{3, TEXT("沧桑欧颜"), TEXT("MFC_Face_3")},
		{4, TEXT("棱角方颌"), TEXT("MFC_Face_4")},
		{5, TEXT("硬朗宽颌"), TEXT("MFC_Face_5")},
		{6, TEXT("厚重国字"), TEXT("MFC_Face_6")},
	};

	inline const FMorphOption EyeShapes[EyeShapeCount] = {
		{0, TEXT("原版双眼"), nullptr},
		{1, TEXT("清澈大眼"), TEXT("MFC_Eye_1")},
		{2, TEXT("俊秀杏眼"), TEXT("MFC_Eye_2")},
		{3, TEXT("星眸剑眼"), TEXT("MFC_Eye_3")},
		{4, TEXT("深邃欧眼"), TEXT("MFC_Eye_4")},
		{5, TEXT("锐利丹凤"), TEXT("MFC_Eye_5")},
		{6, TEXT("冷峻鹰眼"), TEXT("MFC_Eye_6")},
	};

	inline const FMorphOption NoseShapes[NoseShapeCount] = {
		{0, TEXT("原版鼻型"), nullptr},
		{1, TEXT("秀气小鼻"), TEXT("MFC_Nose_1")},
		{2, TEXT("直挺清鼻"), TEXT("MFC_Nose_2")},
		{3, TEXT("精致高鼻"), TEXT("MFC_Nose_3")},
		{4, TEXT("雕塑鹰鼻"), TEXT("MFC_Nose_4")},
		{5, TEXT("英挺直鼻"), TEXT("MFC_Nose_5")},
		{6, TEXT("厚实硬鼻"), TEXT("MFC_Nose_6")},
	};

	inline const FMorphOption MouthShapes[MouthShapeCount] = {
		{0, TEXT("原版唇形"), nullptr},
		{1, TEXT("薄唇清冽"), TEXT("MFC_Mouth_1")},
		{2, TEXT("匀称少年"), TEXT("MFC_Mouth_2")},
		{3, TEXT("立体微翘"), TEXT("MFC_Mouth_3")},
		{4, TEXT("饱满俊唇"), TEXT("MFC_Mouth_4")},
		{5, TEXT("硬朗平唇"), TEXT("MFC_Mouth_5")},
		{6, TEXT("丰厚深唇"), TEXT("MFC_Mouth_6")},
	};

	inline const FMorphOption FemaleFaceShapes[FaceShapeCount] = {
		{0, TEXT("原版轮廓"), nullptr},
		{1, TEXT("甜美鹅蛋"), TEXT("MFC_Face_1")},
		{2, TEXT("清冷瓜子"), TEXT("MFC_Face_2")},
		{3, TEXT("立体御姐"), TEXT("MFC_Face_3")},
		{4, TEXT("冷艳高颧"), TEXT("MFC_Face_4")},
		{5, TEXT("柔美心形"), TEXT("MFC_Face_5")},
		{6, TEXT("英气飒爽"), TEXT("MFC_Face_6")},
	};

	inline const FMorphOption FemaleEyeShapes[EyeShapeCount] = {
		{0, TEXT("原版双眼"), nullptr},
		{1, TEXT("灵动杏眼"), TEXT("MFC_Eye_1")},
		{2, TEXT("清澈鹿眼"), TEXT("MFC_Eye_2")},
		{3, TEXT("魅惑猫眼"), TEXT("MFC_Eye_3")},
		{4, TEXT("深邃欧眼"), TEXT("MFC_Eye_4")},
		{5, TEXT("冷冽凤眼"), TEXT("MFC_Eye_5")},
		{6, TEXT("温柔垂眼"), TEXT("MFC_Eye_6")},
	};

	inline const FMorphOption FemaleNoseShapes[NoseShapeCount] = {
		{0, TEXT("原版鼻型"), nullptr},
		{1, TEXT("娇俏翘鼻"), TEXT("MFC_Nose_1")},
		{2, TEXT("秀气小鼻"), TEXT("MFC_Nose_2")},
		{3, TEXT("直挺仙鼻"), TEXT("MFC_Nose_3")},
		{4, TEXT("立体英鼻"), TEXT("MFC_Nose_4")},
		{5, TEXT("温润琼鼻"), TEXT("MFC_Nose_5")},
		{6, TEXT("深邃混血"), TEXT("MFC_Nose_6")},
	};

	inline const FMorphOption FemaleMouthShapes[MouthShapeCount] = {
		{0, TEXT("原版唇形"), nullptr},
		{1, TEXT("清纯花瓣"), TEXT("MFC_Mouth_1")},
		{2, TEXT("樱桃小口"), TEXT("MFC_Mouth_2")},
		{3, TEXT("微笑欲唇"), TEXT("MFC_Mouth_3")},
		{4, TEXT("立体冷唇"), TEXT("MFC_Mouth_4")},
		{5, TEXT("丰盈蜜唇"), TEXT("MFC_Mouth_5")},
		{6, TEXT("自然气质"), TEXT("MFC_Mouth_6")},
	};

	inline const FMorphOption* FaceShapesFor(bool bFemale) { return bFemale ? FemaleFaceShapes : FaceShapes; }
	inline const FMorphOption* EyeShapesFor(bool bFemale) { return bFemale ? FemaleEyeShapes : EyeShapes; }
	inline const FMorphOption* NoseShapesFor(bool bFemale) { return bFemale ? FemaleNoseShapes : NoseShapes; }
	inline const FMorphOption* MouthShapesFor(bool bFemale) { return bFemale ? FemaleMouthShapes : MouthShapes; }

	struct FGroomStyleOption
	{
		const TCHAR* Key;
		const TCHAR* Label;
		const TCHAR* GroomAssetPath;   // nullptr for bald/none
		const TCHAR* BindingAssetPath; // nullptr for bald/none
	};

	inline const FGroomStyleOption HairStyles[HairStyleCount] = {
		{TEXT("curly_fade"), TEXT("原版卷发"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_curly_fade.GA_MFC_Hair_curly_fade"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_curly_fade.GB_MFC_Hair_curly_fade")},
		{TEXT("side_swept"), TEXT("斜分碎发"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_side_swept.GA_MFC_Hair_side_swept"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_side_swept.GB_MFC_Hair_side_swept")},
		{TEXT("clean"), TEXT("利落短发"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_clean.GA_MFC_Hair_clean"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_clean.GB_MFC_Hair_clean")},
		{TEXT("slick_back"), TEXT("背头型男"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_slick_back.GA_MFC_Hair_slick_back"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_slick_back.GB_MFC_Hair_slick_back")},
		{TEXT("messy"), TEXT("凌乱微卷"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_messy.GA_MFC_Hair_messy"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_messy.GB_MFC_Hair_messy")},
		{TEXT("casual"), TEXT("自然蓬松"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_casual.GA_MFC_Hair_casual"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_casual.GB_MFC_Hair_casual")},
		{TEXT("swept_up"), TEXT("上梳寸顶"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_swept_up.GA_MFC_Hair_swept_up"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_swept_up.GB_MFC_Hair_swept_up")},
		{TEXT("layered"), TEXT("中长层次"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_layered.GA_MFC_Hair_layered"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_layered.GB_MFC_Hair_layered")},
		{TEXT("buzz_cut"), TEXT("硬汉寸头"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Hair/GA_MFC_Hair_buzz_cut.GA_MFC_Hair_buzz_cut"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Hair_buzz_cut.GB_MFC_Hair_buzz_cut")},
		{TEXT("bald"), TEXT("光头"), nullptr, nullptr},
	};

	inline const FGroomStyleOption EyebrowStyles[EyebrowStyleCount] = {
		{TEXT("default"), TEXT("原版浓眉"),
			TEXT("/Game/AsianMale_Jason/Character/Grooms/GA_Eyebrows_M_WideJason.GA_Eyebrows_M_WideJason"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Eyebrows_default.GB_MFC_Eyebrows_default")},
		{TEXT("natural"), TEXT("自然英眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Eyebrows/GA_MFC_Eyebrows_natural.GA_MFC_Eyebrows_natural"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Eyebrows_natural.GB_MFC_Eyebrows_natural")},
		{TEXT("flat_thick"), TEXT("平直粗眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Eyebrows/GA_MFC_Eyebrows_flat_thick.GA_MFC_Eyebrows_flat_thick"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Eyebrows_flat_thick.GB_MFC_Eyebrows_flat_thick")},
		{TEXT("slight_arch"), TEXT("剑眉星目"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Eyebrows/GA_MFC_Eyebrows_slight_arch.GA_MFC_Eyebrows_slight_arch"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Eyebrows_slight_arch.GB_MFC_Eyebrows_slight_arch")},
		{TEXT("slit"), TEXT("酷感断眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Eyebrows/GA_MFC_Eyebrows_slit.GA_MFC_Eyebrows_slit"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Eyebrows_slit.GB_MFC_Eyebrows_slit")},
	};

	inline const FGroomStyleOption BeardStyles[BeardStyleCount] = {
		{TEXT("none"), TEXT("无胡须"), nullptr, nullptr},
		{TEXT("short_stubble"), TEXT("浅胡茬"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Beards/GA_MFC_Beards_short_stubble.GA_MFC_Beards_short_stubble"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Beards_short_stubble.GB_MFC_Beards_short_stubble")},
		{TEXT("mid_stubble"), TEXT("浓胡茬"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Beards/GA_MFC_Beards_mid_stubble.GA_MFC_Beards_mid_stubble"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Beards_mid_stubble.GB_MFC_Beards_mid_stubble")},
		{TEXT("goatee"), TEXT("山羊胡"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Beards/GA_MFC_Beards_goatee.GA_MFC_Beards_goatee"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Beards_goatee.GB_MFC_Beards_goatee")},
		{TEXT("short_full"), TEXT("短络腮胡"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Beards/GA_MFC_Beards_short_full.GA_MFC_Beards_short_full"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Beards_short_full.GB_MFC_Beards_short_full")},
		{TEXT("long_full"), TEXT("大胡子"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Grooms/Beards/GA_MFC_Beards_long_full.GA_MFC_Beards_long_full"),
			TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Bindings/GB_MFC_Beards_long_full.GB_MFC_Beards_long_full")},
	};

	inline const FGroomStyleOption FemaleHairStyles[HairStyleCount] = {
		{TEXT("long_straight"), TEXT("原版直长发"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_long_straight.GA_FFC_Hair_long_straight"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_long_straight.GB_FFC_Hair_long_straight")},
		{TEXT("long_bangs"), TEXT("齐刘海长发"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_long_bangs.GA_FFC_Hair_long_bangs"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_long_bangs.GB_FFC_Hair_long_bangs")},
		{TEXT("low_ponytail"), TEXT("气质低马尾"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_low_ponytail.GA_FFC_Hair_low_ponytail"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_low_ponytail.GB_FFC_Hair_low_ponytail")},
		{TEXT("updo_bun"), TEXT("高雅盘发"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_updo_bun.GA_FFC_Hair_updo_bun"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_updo_bun.GB_FFC_Hair_updo_bun")},
		{TEXT("updo_buns"), TEXT("双丸子头"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_updo_buns.GA_FFC_Hair_updo_buns"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_updo_buns.GB_FFC_Hair_updo_buns")},
		{TEXT("updo_braids"), TEXT("编发盘髻"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_updo_braids.GA_FFC_Hair_updo_braids"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_updo_braids.GB_FFC_Hair_updo_braids")},
		{TEXT("bob_straight"), TEXT("俐落直波波"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_bob_straight.GA_FFC_Hair_bob_straight"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_bob_straight.GB_FFC_Hair_bob_straight")},
		{TEXT("bob_bangs"), TEXT("刘海波波头"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_bob_bangs.GA_FFC_Hair_bob_bangs"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_bob_bangs.GB_FFC_Hair_bob_bangs")},
		{TEXT("bob_curly"), TEXT("法式微卷波"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_bob_curly.GA_FFC_Hair_bob_curly"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_bob_curly.GB_FFC_Hair_bob_curly")},
		{TEXT("pixie"), TEXT("飒爽短发"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Hair/GA_FFC_Hair_pixie.GA_FFC_Hair_pixie"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Hair_pixie.GB_FFC_Hair_pixie")},
	};

	inline const FGroomStyleOption FemaleEyebrowStyles[EyebrowStyleCount] = {
		{TEXT("default"), TEXT("原版柔雾眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyebrows/GA_FFC_Eyebrows_default.GA_FFC_Eyebrows_default"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyebrows_default.GB_FFC_Eyebrows_default")},
		{TEXT("slight_arch"), TEXT("经典柳叶眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyebrows/GA_FFC_Eyebrows_slight_arch.GA_FFC_Eyebrows_slight_arch"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyebrows_slight_arch.GB_FFC_Eyebrows_slight_arch")},
		{TEXT("fine"), TEXT("精致纤细眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyebrows/GA_FFC_Eyebrows_fine.GA_FFC_Eyebrows_fine"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyebrows_fine.GB_FFC_Eyebrows_fine")},
		{TEXT("flat_thin"), TEXT("清纯平直眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyebrows/GA_FFC_Eyebrows_flat_thin.GA_FFC_Eyebrows_flat_thin"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyebrows_flat_thin.GB_FFC_Eyebrows_flat_thin")},
		{TEXT("natural"), TEXT("自然野生眉"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyebrows/GA_FFC_Eyebrows_natural.GA_FFC_Eyebrows_natural"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyebrows_natural.GB_FFC_Eyebrows_natural")},
	};

	// Female eyelashes mapped onto BeardStyleId (0..5) so FFPSFaceCustomization retains binary & net compatibility
	inline const FGroomStyleOption FemaleEyelashStyles[BeardStyleCount] = {
		{TEXT("thick_curl"), TEXT("浓密卷翘"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyelashes/GA_FFC_Eyelashes_thick_curl.GA_FFC_Eyelashes_thick_curl"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyelashes_thick_curl.GB_FFC_Eyelashes_thick_curl")},
		{TEXT("curl"), TEXT("灵动翘睫"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyelashes/GA_FFC_Eyelashes_curl.GA_FFC_Eyelashes_curl"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyelashes_curl.GB_FFC_Eyelashes_curl")},
		{TEXT("slight_curl"), TEXT("自然微卷"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyelashes/GA_FFC_Eyelashes_slight_curl.GA_FFC_Eyelashes_slight_curl"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyelashes_slight_curl.GB_FFC_Eyelashes_slight_curl")},
		{TEXT("fine"), TEXT("纤细清透"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyelashes/GA_FFC_Eyelashes_fine.GA_FFC_Eyelashes_fine"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyelashes_fine.GB_FFC_Eyelashes_fine")},
		{TEXT("thin"), TEXT("淡雅裸睫"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyelashes/GA_FFC_Eyelashes_thin.GA_FFC_Eyelashes_thin"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyelashes_thin.GB_FFC_Eyelashes_thin")},
		{TEXT("sparse"), TEXT("极简素颜"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Grooms/Eyelashes/GA_FFC_Eyelashes_sparse.GA_FFC_Eyelashes_sparse"),
			TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/Bindings/GB_FFC_Eyelashes_sparse.GB_FFC_Eyelashes_sparse")},
	};

	inline const FGroomStyleOption* HairStylesFor(bool bFemale) { return bFemale ? FemaleHairStyles : HairStyles; }
	inline const FGroomStyleOption* EyebrowStylesFor(bool bFemale) { return bFemale ? FemaleEyebrowStyles : EyebrowStyles; }
	inline const FGroomStyleOption* SecondaryFacialStylesFor(bool bFemale) { return bFemale ? FemaleEyelashStyles : BeardStyles; }

	struct FHairColorOption
	{
		const TCHAR* Label;
		FColor SwatchSRGB;
		float Melanin;
		float Redness;
		FLinearColor Dye;
	};

	// Calibrated for M_hair_v4 exponential melanin curve (0.99=jet black, 0.82=dark brown, 0.68=chestnut, 0.48=blonde, 0.32=cool silver)
	inline const FHairColorOption HairColors[HairColorCount] = {
		{TEXT("墨黑"),   FColor(28, 28, 30),   0.99f, 0.00f, FLinearColor(0.90f, 0.92f, 0.97f, 1.0f)},
		{TEXT("深褐"),   FColor(62, 44, 34),   0.82f, 0.24f, FLinearColor(1.00f, 0.94f, 0.86f, 1.0f)},
		{TEXT("栗棕"),   FColor(106, 68, 44),  0.68f, 0.44f, FLinearColor(1.00f, 0.86f, 0.72f, 1.0f)},
		{TEXT("亚麻金"), FColor(178, 152, 108),0.48f, 0.24f, FLinearColor(0.96f, 0.88f, 0.70f, 1.0f)},
		{TEXT("冷灰棕"), FColor(112, 114, 120),0.60f, 0.04f, FLinearColor(0.84f, 0.88f, 0.95f, 1.0f)},
		{TEXT("冷银灰"), FColor(186, 192, 204),0.32f, 0.02f, FLinearColor(0.76f, 0.82f, 0.92f, 1.0f)},
		{TEXT("暗酒红"), FColor(118, 42, 42),  0.66f, 0.88f, FLinearColor(0.95f, 0.36f, 0.32f, 1.0f)},
		{TEXT("炭蓝黑"), FColor(44, 58, 78),   0.80f, 0.02f, FLinearColor(0.55f, 0.72f, 0.98f, 1.0f)},
	};

	struct FQuickSkinToneOption
	{
		const TCHAR* Label;
		FColor SwatchSRGB;
		int8 Lightness;
		int8 Warmth;
	};
	inline constexpr int32 QuickSkinToneCount = 5;
	inline const FQuickSkinToneOption QuickSkinTones[QuickSkinToneCount] = {
		{TEXT("白皙"), FColor(236, 206, 186),  28,  -6},
		{TEXT("象牙"), FColor(224, 190, 166),  14,   0},
		{TEXT("自然"), FColor(206, 168, 140),   0,   0},
		{TEXT("小麦"), FColor(182, 138, 108), -16,  10},
		{TEXT("古铜"), FColor(152, 108, 80),  -30,  18},
	};

	inline const TCHAR* PresetPortraitPaths[PresetCount] = {
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_01.T_MFC_Preset_01"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_02.T_MFC_Preset_02"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_03.T_MFC_Preset_03"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_04.T_MFC_Preset_04"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_05.T_MFC_Preset_05"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_06.T_MFC_Preset_06"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_07.T_MFC_Preset_07"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_08.T_MFC_Preset_08"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_09.T_MFC_Preset_09"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_10.T_MFC_Preset_10"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_11.T_MFC_Preset_11"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_12.T_MFC_Preset_12"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_13.T_MFC_Preset_13"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_14.T_MFC_Preset_14"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_15.T_MFC_Preset_15"),
		TEXT("/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/UI/T_MFC_Preset_16.T_MFC_Preset_16"),
	};

	inline const TCHAR* FemalePresetPortraitPaths[PresetCount] = {
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_01.T_FFC_Preset_01"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_02.T_FFC_Preset_02"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_03.T_FFC_Preset_03"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_04.T_FFC_Preset_04"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_05.T_FFC_Preset_05"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_06.T_FFC_Preset_06"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_07.T_FFC_Preset_07"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_08.T_FFC_Preset_08"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_09.T_FFC_Preset_09"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_10.T_FFC_Preset_10"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_11.T_FFC_Preset_11"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_12.T_FFC_Preset_12"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_13.T_FFC_Preset_13"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_14.T_FFC_Preset_14"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_15.T_FFC_Preset_15"),
		TEXT("/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/T_FFC_Preset_16.T_FFC_Preset_16"),
	};

	inline const TCHAR* PresetPortraitPathFor(bool bFemale, int32 Index)
	{
		const int32 Idx = FMath::Clamp(Index, 0, PresetCount - 1);
		return bFemale ? FemalePresetPortraitPaths[Idx] : PresetPortraitPaths[Idx];
	}

	struct FEyeColorOption
	{
		const TCHAR* Label;
		FColor SwatchSRGB;
		float PrimaryHue;
		float PrimaryValue;
		float SecondaryHue;
		float SecondaryValue;
		float GlobalSaturation;
		FLinearColor IrisMultiply;
	};

	// Tuned for MI_MFC_Eye (Use Baked Material = False, procedural MetaHuman iris on Jason)
	inline const FEyeColorOption EyeColors[EyeColorCount] = {
		{TEXT("深黑棕"), FColor(48, 34, 26),    0.06f, 0.14f, 0.08f, 0.10f, 0.65f, FLinearColor(1.00f, 1.00f, 1.00f, 1.0f)},
		{TEXT("暖琥珀"), FColor(156, 98, 42),   0.08f, 0.56f, 0.11f, 0.40f, 1.35f, FLinearColor(1.05f, 0.92f, 0.72f, 1.0f)},
		{TEXT("浅榛棕"), FColor(122, 102, 68),  0.12f, 0.44f, 0.17f, 0.34f, 0.95f, FLinearColor(1.00f, 0.96f, 0.84f, 1.0f)},
		{TEXT("冷灰蓝"), FColor(102, 134, 158), 0.57f, 0.48f, 0.54f, 0.35f, 0.85f, FLinearColor(0.86f, 0.96f, 1.08f, 1.0f)},
		{TEXT("深海蓝"), FColor(48, 96, 168),   0.61f, 0.45f, 0.58f, 0.30f, 1.45f, FLinearColor(0.75f, 0.90f, 1.15f, 1.0f)},
		{TEXT("森林绿"), FColor(68, 128, 92),   0.38f, 0.42f, 0.28f, 0.32f, 1.25f, FLinearColor(0.85f, 1.08f, 0.88f, 1.0f)},
		{TEXT("冰银灰"), FColor(168, 180, 192), 0.56f, 0.64f, 0.55f, 0.50f, 0.28f, FLinearColor(1.02f, 1.05f, 1.10f, 1.0f)},
		{TEXT("暗金瞳"), FColor(204, 158, 66),  0.11f, 0.74f, 0.08f, 0.55f, 1.50f, FLinearColor(1.15f, 0.98f, 0.68f, 1.0f)},
	};

	struct FFemaleEyeColorOption
	{
		float PrimaryHue;
		float PrimaryValue;
		float SecondaryHue;
		float SecondaryValue;
		float GlobalSaturation;
		FLinearColor IrisMultiply;
		float ShadowDetailsAmount;
		FLinearColor ShadowDetailsColor;
	};

	// Empirically calibrated for Kaitlin's M_eye_eyeball_unified (MI_FFC_EyeL/R, blue-origin hue wheel: 0.0=blue, 0.45=green, 0.72=gold/amber, 0.86=brown)
	inline const FFemaleEyeColorOption FemaleEyeColors[EyeColorCount] = {
		/* 0 深黑棕 */ {0.86f, 0.44f, 0.88f, 0.30f, 0.58f, FLinearColor(0.88f, 0.72f, 0.56f, 1.0f), 0.58f, FLinearColor(0.10f, 0.05f, 0.015f, 1.0f)},
		/* 1 暖琥珀 */ {0.74f, 0.90f, 0.80f, 0.64f, 0.85f, FLinearColor(1.32f, 0.90f, 0.46f, 1.0f), 0.42f, FLinearColor(0.20f, 0.10f, 0.020f, 1.0f)},
		/* 2 浅榛棕 */ {0.72f, 0.84f, 0.78f, 0.64f, 0.58f, FLinearColor(1.14f, 1.00f, 0.72f, 1.0f), 0.48f, FLinearColor(0.16f, 0.10f, 0.030f, 1.0f)},
		/* 3 冷灰蓝 */ {0.16f, 0.92f, 0.14f, 0.72f, 0.34f, FLinearColor(0.94f, 1.06f, 1.20f, 1.0f), 0.38f, FLinearColor(0.05f, 0.08f, 0.130f, 1.0f)},
		/* 4 深海蓝 */ {0.08f, 0.72f, 0.10f, 0.50f, 0.72f, FLinearColor(0.68f, 0.92f, 1.24f, 1.0f), 0.44f, FLinearColor(0.02f, 0.06f, 0.140f, 1.0f)},
		/* 5 森林绿 */ {0.45f, 0.80f, 0.52f, 0.58f, 0.68f, FLinearColor(0.82f, 1.14f, 0.86f, 1.0f), 0.44f, FLinearColor(0.03f, 0.11f, 0.050f, 1.0f)},
		/* 6 冰银灰 */ {0.18f, 1.00f, 0.18f, 0.88f, 0.00f, FLinearColor(1.12f, 1.15f, 1.22f, 1.0f), 0.22f, FLinearColor(0.12f, 0.14f, 0.170f, 1.0f)},
		/* 7 暗金瞳 */ {0.66f, 0.96f, 0.72f, 0.72f, 0.95f, FLinearColor(1.38f, 1.08f, 0.42f, 1.0f), 0.36f, FLinearColor(0.22f, 0.14f, 0.020f, 1.0f)},
	};

	enum class ESculptGroup : uint8 { Face, Eye, Nose, Mouth };

	struct FSculptSliderDesc
	{
		ESculptGroup Group;
		const TCHAR* Label;
		const TCHAR* LeftHint;
		const TCHAR* RightHint;
		const TCHAR* MorphName;
		int8 FFPSFaceCustomization::* Field;
	};

	inline const FSculptSliderDesc SculptSliders[] = {
		{ESculptGroup::Face,  TEXT("下颌宽窄"), TEXT("窄"), TEXT("宽"), TEXT("MFC_Sculpt_JawWidth"),      &FFPSFaceCustomization::JawWidth},
		{ESculptGroup::Face,  TEXT("下巴长短"), TEXT("短"), TEXT("长"), TEXT("MFC_Sculpt_ChinLength"),    &FFPSFaceCustomization::ChinLength},
		{ESculptGroup::Face,  TEXT("下巴方尖"), TEXT("尖"), TEXT("方"), TEXT("MFC_Sculpt_ChinShape"),     &FFPSFaceCustomization::ChinShape},
		{ESculptGroup::Face,  TEXT("颧骨宽窄"), TEXT("窄"), TEXT("宽"), TEXT("MFC_Sculpt_CheekWidth"),    &FFPSFaceCustomization::CheekWidth},
		{ESculptGroup::Face,  TEXT("颧骨高低"), TEXT("低"), TEXT("高"), TEXT("MFC_Sculpt_CheekHeight"),   &FFPSFaceCustomization::CheekHeight},
		{ESculptGroup::Face,  TEXT("面颊丰瘦"), TEXT("瘦"), TEXT("丰"), TEXT("MFC_Sculpt_CheekFullness"), &FFPSFaceCustomization::CheekFullness},
		{ESculptGroup::Face,  TEXT("额头宽窄"), TEXT("窄"), TEXT("宽"), TEXT("MFC_Sculpt_ForeheadWidth"), &FFPSFaceCustomization::ForeheadWidth},

		{ESculptGroup::Eye,   TEXT("眼距宽窄"), TEXT("近"), TEXT("远"), TEXT("MFC_Sculpt_EyeSpacing"),    &FFPSFaceCustomization::EyeSpacing},
		{ESculptGroup::Eye,   TEXT("眼位高低"), TEXT("低"), TEXT("高"), TEXT("MFC_Sculpt_EyeHeight"),     &FFPSFaceCustomization::EyeHeight},
		{ESculptGroup::Eye,   TEXT("眼角倾斜"), TEXT("垂"), TEXT("挑"), TEXT("MFC_Sculpt_EyeTilt"),       &FFPSFaceCustomization::EyeTilt},
		{ESculptGroup::Eye,   TEXT("眉骨深浅"), TEXT("平"), TEXT("深"), TEXT("MFC_Sculpt_BrowDepth"),     &FFPSFaceCustomization::BrowDepth},

		{ESculptGroup::Nose,  TEXT("鼻梁高低"), TEXT("低"), TEXT("高"), TEXT("MFC_Sculpt_NoseHeight"),    &FFPSFaceCustomization::NoseHeight},
		{ESculptGroup::Nose,  TEXT("鼻翼宽窄"), TEXT("窄"), TEXT("宽"), TEXT("MFC_Sculpt_NoseWidth"),     &FFPSFaceCustomization::NoseWidth},
		{ESculptGroup::Nose,  TEXT("鼻尖长短"), TEXT("短"), TEXT("长"), TEXT("MFC_Sculpt_NoseLength"),    &FFPSFaceCustomization::NoseLength},

		{ESculptGroup::Mouth, TEXT("嘴角宽窄"), TEXT("窄"), TEXT("宽"), TEXT("MFC_Sculpt_MouthWidth"),    &FFPSFaceCustomization::MouthWidth},
		{ESculptGroup::Mouth, TEXT("唇部厚薄"), TEXT("薄"), TEXT("厚"), TEXT("MFC_Sculpt_LipThickness"),  &FFPSFaceCustomization::LipThickness},
	};
	inline constexpr int32 SculptSliderCount = static_cast<int32>(UE_ARRAY_COUNT(SculptSliders));

	struct FPresetCombo
	{
		const TCHAR* Name;
		const TCHAR* Tagline;
		const TCHAR* HairId;
		FFPSFaceCustomization Face;
	};

	FPSGAME_API const FPresetCombo& GetPreset(int32 Index);
	FPSGAME_API const FPresetCombo& GetFemalePreset(int32 Index);

	inline const FPresetCombo& GetPresetFor(bool bFemale, int32 Index)
	{
		return bFemale ? GetFemalePreset(Index) : GetPreset(Index);
	}

	inline int32 FindHairIndex(FName HairId, bool bFemale = false)
	{
		const FGroomStyleOption* Styles = HairStylesFor(bFemale);
		for (int32 I = 0; I < HairStyleCount; ++I)
		{
			if (HairId == FName(Styles[I].Key)) return I;
		}
		return 0;
	}

	inline FName EyebrowKey(uint8 Id, bool bFemale = false)
	{
		return FName(EyebrowStylesFor(bFemale)[FMath::Min<uint8>(Id, EyebrowStyleCount - 1)].Key);
	}
	inline FName BeardKey(uint8 Id) { return FName(BeardStyles[FMath::Min<uint8>(Id, BeardStyleCount - 1)].Key); }
	inline FName EyelashKey(uint8 Id) { return FName(FemaleEyelashStyles[FMath::Min<uint8>(Id, BeardStyleCount - 1)].Key); }
}
