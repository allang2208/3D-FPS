#pragma once
#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

// Source geometry is fitted to the current AKM V9 rig. WPN_root inherits 100x
// FBX scale, so these measured root-local mounts are expressed in metres.
namespace Saiga12KWeaponAssets
{
inline constexpr const TCHAR* Definition=TEXT("ue_saiga12k");
inline constexpr const TCHAR* MeshPath=TEXT("/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.SK_Saiga12K_Manny");
inline constexpr const TCHAR* FireSoundPath=TEXT("/Game/Weapons/Saiga12K/Shots_R1/S_S12K_Open_01");
inline constexpr const TCHAR* SuppressedSoundPath=TEXT("/Game/Weapons/Saiga12K/Shots_R1/S_S12K_Suppressed_01");
inline constexpr int32 ShotVariantCount=4;
inline constexpr int32 PelletCount=8;
inline constexpr float MinimumAttackInterval=.12f;
inline const FVector Muzzle(.0008,.593942075,.03953);
inline const FVector Rear(.0008,.17414625,.0912);
inline const FVector Front(.0008,.39626875,.0915725);
inline bool Matches(const USkeletalMeshComponent* Mesh)
{return Mesh&&Mesh->GetSkeletalMeshAsset()&&Mesh->GetSkeletalMeshAsset()->GetPathName().StartsWith(TEXT("/Game/Weapons/Saiga12K/"));}
// Each installed fore-end has a complete support-arm sequence, including release and return.
inline constexpr const TCHAR* MotionRoot=TEXT("/Game/Weapons/Saiga12K/AKM_R2/");
inline FString Grip(const FString& Rail)
{
    if (Rail == TEXT("angled_foregrip")) return TEXT("angled");
    if (Rail == TEXT("vertical_foregrip")) return TEXT("vertical");
    if (Rail == TEXT("tactical_vertical_foregrip")) return TEXT("tactical_vertical");
    if (Rail == TEXT("canted_foregrip")) return TEXT("canted");
    if (Rail == TEXT("prism_handstop")) return TEXT("prism");
    return TEXT("base");
}
inline FString AnimationPath(const TCHAR* Clip,const FString& Family=TEXT("base"))
{
    const FString Stem=FString::Printf(TEXT("A_S12K_%s_%s"),*Family,Clip);
    return FString::Printf(TEXT("%s%s/%s.%s"),MotionRoot,*Family,*Stem,*Stem);
}
// Local to hand_l at the first frame carrying the replacement 20-round drum (45/60, R5 zero-twist knockout).
inline FTransform IncomingDrum()
{
    return FTransform(FQuat(0.318212,0.644859,-0.314135,0.619852),FVector(0.159158,-0.134213,0.039954),FVector(.01));
}
}
