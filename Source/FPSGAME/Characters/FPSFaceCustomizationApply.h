#pragma once

#include "CoreMinimal.h"
#include "FPSFaceCustomizationTypes.h"

class USkeletalMeshComponent;
class UMeshComponent;
class UGroomComponent;

/**
 * Shared runtime applicator for male face customization (morph targets, eye/skin/hair MIDs).
 * Used identically by UFPSPlayerBodyComponent (in-world & multiplayer) and UColdSteelFaceCustomizerWidget (3D studio).
 */
namespace FPSFaceCustomizationApply
{
	/** Apply all 40 MFC_* morph target weights on HeadMesh. */
	FPSGAME_API void ApplyMorphTargets(USkeletalMeshComponent* HeadMesh, const FFPSFaceCustomization& Face);

	/** Sync matching MFC_* face morph targets onto adaptive skeletal head equipment (e.g. helmet chinstrap). No-op on static or non-morph hats. */
	FPSGAME_API void ApplyHeadEquipmentMorphTargets(UMeshComponent* HeadEquipment, const FFPSFaceCustomization& Face);

	/** Apply procedural iris eye color parameters on HeadMesh's mat_eye slot. */
	FPSGAME_API void ApplyEyeColor(USkeletalMeshComponent* HeadMesh, const FFPSFaceCustomization& Face);

	/** Apply synchronized skin tone adjustments to HeadMesh (lambert1) and optional BodyMesh skin slots. */
	FPSGAME_API void ApplySkinTone(USkeletalMeshComponent* HeadMesh, USkeletalMeshComponent* BodyMesh, const FFPSFaceCustomization& Face);

	/** Apply hair/eyebrow/beard melanin/redness/dye parameters to all non-eyelash GroomComponents. */
	FPSGAME_API void ApplyHairColor(const TArray<TObjectPtr<UGroomComponent>>& Grooms, const FFPSFaceCustomization& Face);

	/** Apply morph targets + eye color + skin tone + hair color in one call. */
	FPSGAME_API void ApplyAll(
		USkeletalMeshComponent* HeadMesh,
		USkeletalMeshComponent* BodyMesh,
		const TArray<TObjectPtr<UGroomComponent>>& Grooms,
		const FFPSFaceCustomization& Face);
}
