#pragma once
#include "CoreMinimal.h"

class UPrimitiveComponent;
class UStaticMeshComponent;

/** Crystal Dagger exclusive Legendary rune ("星蚀·月晶纹") visual & identity helpers. */
namespace AstralEclipseRune
{
inline const TCHAR* WeaponDef=TEXT("ue_crystal_dagger");
inline const TCHAR* Slot=TEXT("blade_2");
inline const TCHAR* Id=TEXT("crystal_rune_astral_eclipse");
inline const TCHAR* StatusEffectType=TEXT("lunarCrystal");

inline const TCHAR* SlashRiftMaterial=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/M_AstralSlashRift.M_AstralSlashRift");
inline const TCHAR* BladeMotesMaterial=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/M_AstralBladeMotes.M_AstralBladeMotes");
inline const TCHAR* CrystalMarkMaterial=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/M_AstralCrystal_Mark.M_AstralCrystal_Mark");
inline const TCHAR* CrescentRingMaterial=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/M_AstralCrescentRing.M_AstralCrescentRing");
inline const TCHAR* ShatterWaveMaterial=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/M_AstralShatterWave.M_AstralShatterWave");
inline const TCHAR* PrismNeedleMaterial=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/M_AstralPrismNeedle.M_AstralPrismNeedle");

inline const TCHAR* ClusterSMesh=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/SM_AstralCrystal_ClusterS.SM_AstralCrystal_ClusterS");
inline const TCHAR* ClusterMMesh=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/SM_AstralCrystal_ClusterM.SM_AstralCrystal_ClusterM");
inline const TCHAR* CrownLMesh=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/SM_AstralCrystal_CrownL.SM_AstralCrystal_CrownL");
inline const TCHAR* CrescentRingMesh=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/SM_AstralCrescentRing.SM_AstralCrescentRing");
inline const TCHAR* ShardNeedleMesh=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/SM_AstralShardNeedle.SM_AstralShardNeedle");
inline const TCHAR* ShockRingMesh=TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/VFX/SM_AstralShockRing.SM_AstralShockRing");

inline const TCHAR* ImpactSound=TEXT("/Game/Weapons/AzureRunesword20260913/StarfallGuard20261030/ImpactRefinementV2/S_StarfallCrystalImpact.S_StarfallCrystalImpact");

inline constexpr int32 MaxStacks=6;
inline constexpr float MarkDurationSeconds=8.0f;
inline constexpr float ToughnessPerStack=0.04f;
inline constexpr int32 ManualDetonateMinStacks=3;
inline constexpr float DetonateDamagePerStackRatio=0.45f;
inline constexpr float DetonateToughnessPerStack=25.0f;
inline constexpr float DetonateCooldownSeconds=0.40f;
inline constexpr float RefractRadiusCM=350.0f;
inline constexpr int32 RefractMaxTargets=4;
inline constexpr float RefractDamageRatio=0.50f;
inline constexpr float RefractToughness=35.0f;
inline constexpr int32 RefractGrantStacks=2;
inline constexpr float RefluxStamina=12.0f;
inline constexpr float RefluxCooldownSeconds=1.0f;

inline bool InstalledInParts(const FString& Definition,const TMap<FString,FString>& Parts)
{
    return Definition==WeaponDef&&Parts.FindRef(Slot)==Id;
}

extern const FName HolderTag;
UPrimitiveComponent* FindBladeMotes(const UPrimitiveComponent* Blade);
void MatchVisibility(const UPrimitiveComponent* Blade);
bool HasAstralMaterial(const UStaticMeshComponent* Blade);
void RefreshBladeMotes(UStaticMeshComponent* Blade,bool bActive);
void RefreshBladeMotes(UStaticMeshComponent* Blade);
void ClearBladeMotes(UStaticMeshComponent* Blade);
}
