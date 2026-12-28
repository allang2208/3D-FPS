#pragma once
#include "Super90WeaponAssets.h"
#include "Super90MW22Assets.h"
#include "M870WeaponAssets.h"
#include "OverUnder725Assets.h"

// The existing per-shell authority/receipt protocol is shared; each weapon
// keeps its own mesh, animation, mechanical clock and attachment definitions.
namespace TubeShotgunAssets
{
inline bool Supports(const FString& Definition)
{return Definition==Super90WeaponAssets::Definition||Definition==M870WeaponAssets::Definition||Definition==OverUnder725::Id;}
inline bool Supports(FName Definition)
{return Definition==FName(Super90WeaponAssets::Definition)||Definition==FName(M870WeaponAssets::Definition)||Definition==FName(OverUnder725::Id);}
inline bool MatchesMesh(const FString& Path)
{return Path==Super90WeaponAssets::MeshPath||Path==Super90MW22Assets::MeshPath||Path==M870WeaponAssets::MeshPath||Path==M870MW19Assets::MeshPath||OverUnder725::IsMesh(Path);}
inline double MinimumInterval(const FString& Definition)
{return Definition==OverUnder725::Id?0.12:Definition==M870WeaponAssets::Definition?M870WeaponAssets::MinimumAttackInterval:Super90WeaponAssets::MinimumAttackInterval;}
}
