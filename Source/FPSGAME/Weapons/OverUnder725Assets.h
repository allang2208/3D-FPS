#pragma once
#include "CoreMinimal.h"

class USkeletalMeshComponent;

// R6 / Motion R4. All times below use the same 60 Hz source clock as the
// authored shell props, regardless of playback speed or network ownership.
namespace OverUnder725
{
inline constexpr const TCHAR* Id = TEXT("ue_725");
inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/OverUnder725");
inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/OverUnder725/SK_725_Manny.SK_725_Manny");
inline constexpr const TCHAR* QuickLoad = TEXT("725_fast_load");
inline constexpr const TCHAR* BarrelSlot = TEXT("barrel");
inline constexpr const TCHAR* ShortBarrel = TEXT("725_short_barrel");
inline constexpr const TCHAR* ShortMeshPath = TEXT("/Game/Weapons/OverUnder725/SK_725_Manny_Short.SK_725_Manny_Short");
inline constexpr const TCHAR* Stockless = TEXT("725_stockless");
inline constexpr const TCHAR* Carrier = TEXT("/Game/Weapons/OverUnder725/Stocks/SK_725_Carrier.SK_725_Carrier");
inline constexpr const TCHAR* ShortCarrier = TEXT("/Game/Weapons/OverUnder725/Stocks/SK_725_Carrier_Short.SK_725_Carrier_Short");
inline bool UsesCarrier(const FString& Path) { return Path==Carrier || Path==ShortCarrier; }
const TCHAR* RearPath(const FString& Stock);
const TCHAR* BarrelMesh(const FString& Part, const FString& Stock);
inline bool IsMesh(const FString& Path) { return Path==MeshPath || Path==ShortMeshPath || UsesCarrier(Path); }
bool ApplyBarrel(USkeletalMeshComponent* Host, const FString& Part, const FString& Stock);
inline constexpr const TCHAR* ModeKey = TEXT("overUnderPaired");
inline constexpr int32 Capacity = 2;
inline constexpr int32 PelletCount = 12;
inline constexpr float PairedRecoil = 1.6f;
inline bool UsesPellets(const FString& AmmoId)
{
    return AmmoId==TEXT("ammo_12g") || AmmoId==TEXT("ammo_12g_flechette");
}
inline int32 ResolveProjectileCount(const FString& Weapon,const FString& AmmoId,int32 AmmoCount)
{
    return Weapon==Id && UsesPellets(AmmoId) ? PelletCount : AmmoCount;
}
inline constexpr float Single = 182.f/60.f;
inline constexpr float Both = 216.f/60.f;
inline constexpr float QuickSingle = 130.f/60.f;
inline constexpr float QuickBoth = 134.f/60.f;
inline FString AnimationPath(const TCHAR* Key)
{
    return FString::Printf(TEXT("%s/Animations/A_725_%s.A_725_%s"),Root,Key,Key);
}
inline FString SoundPath(const TCHAR* Key)
{
    return FString::Printf(TEXT("%s/Audio/S_725_%s.S_725_%s"),Root,Key,Key);
}
inline float Reference(bool bQuick,bool bBoth)
{
    return bQuick ? (bBoth?QuickBoth:QuickSingle) : (bBoth?Both:Single);
}
inline float Seat(int32 Index,bool bQuick,bool bBoth)
{
    return (bQuick ? (bBoth ? 66.f : 62.f) : (Index>0 ? 120.f : 86.f))/60.f;
}
inline const TCHAR* ReloadName(bool bQuick,bool bEmpty,int32 Count)
{
    if (Count>1) return bQuick?TEXT("reload_empty_fast"):TEXT("reload_empty");
    if (bEmpty) return bQuick?TEXT("reload_fast_one"):TEXT("reload_one");
    return bQuick?TEXT("reload_fast"):TEXT("reload");
}
inline bool IsCartridge(FName Slot)
{
    return Slot==TEXT("AP725_Hull")||Slot==TEXT("AP725_Brass")||Slot==TEXT("AP725_Primer")||Slot==TEXT("AP725_Steel");
}
inline constexpr const TCHAR* Clips[]={
    TEXT("idle"),TEXT("aim_idle"),TEXT("draw_first"),TEXT("draw"),TEXT("holster"),TEXT("fire"),TEXT("fire_ads"),TEXT("fire_last"),
    TEXT("double"),TEXT("ads_in"),TEXT("ads_out"),TEXT("inspect"),TEXT("reload"),TEXT("reload_empty"),TEXT("reload_one"),
    TEXT("reload_fast"),TEXT("reload_empty_fast"),TEXT("reload_fast_one"),TEXT("walk_loop"),TEXT("jog_loop"),TEXT("jog_out"),
    TEXT("sprint_in"),TEXT("sprint_loop"),TEXT("sprint_out"),TEXT("super_sprint_in"),TEXT("super_sprint_loop"),TEXT("super_sprint_out"),
    TEXT("jump"),TEXT("freefall_loop"),TEXT("jump_land"),TEXT("melee_miss_01"),TEXT("melee_hit_01"),TEXT("melee_miss_02"),TEXT("melee_hit_02")};
inline constexpr const TCHAR* Sounds[]={TEXT("draw_first"),TEXT("draw"),TEXT("holster"),TEXT("inspect"),TEXT("ads_in"),TEXT("ads_out"),
    TEXT("reload"),TEXT("reload_empty"),TEXT("reload_fast"),TEXT("reload_empty_fast"),TEXT("melee_miss_01"),TEXT("melee_miss_02"),
    TEXT("melee_hit_01"),TEXT("melee_hit_02"),TEXT("shot_1"),TEXT("shot_2"),TEXT("shot_3"),TEXT("shot_4")};
}
