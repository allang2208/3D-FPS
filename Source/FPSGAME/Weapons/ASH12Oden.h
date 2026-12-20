#pragma once

#include "ASH12Eclipse.h"
#include "ASH12OdenAudio.h"
#include "Components/SkeletalMeshComponent.h"

namespace ASH12Oden
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/ASH12/Oden_R1");
    inline const TCHAR* Family(const FString& Body)
    {
        if (Body == ASH12Eclipse::RoseId) return TEXT("RL");
        if (Body == ASH12Eclipse::Id) return TEXT("EX");
        return TEXT("OT");
    }
    inline const TCHAR* Family(const USkeletalMeshComponent* Mesh)
    {
        if (ASH12Eclipse::RoseOn(Mesh)) return TEXT("RL");
        if (ASH12Eclipse::InstalledOn(Mesh)) return TEXT("EX");
        return TEXT("OT");
    }
    inline bool LongMag(const FString& Mag)
    {
        return Mag == TEXT("ext_mag") || Mag == ASH12Eclipse::RoseLong || Mag == ASH12Eclipse::LongMagazine;
    }
    inline FString Path(const TCHAR* Fam, const TCHAR* Clip, bool bLong = false)
    {
        const FString Stem = FString::Printf(TEXT("A_ASH12_%s_%s%s"), Fam, Clip, bLong ? TEXT("_long") : TEXT(""));
        return FString::Printf(TEXT("%s/%s/%s.%s"), Root, Fam, *Stem, *Stem);
    }
    inline constexpr const TCHAR* Common[] = {
        TEXT("idle"), TEXT("aim_idle"), TEXT("fire"), TEXT("fire_ads"), TEXT("draw"), TEXT("draw_first"),
        TEXT("holster"), TEXT("inspect"), TEXT("ads_in"), TEXT("ads_out"), TEXT("walk_loop"), TEXT("jog_loop"),
        TEXT("jog_out"), TEXT("jump"), TEXT("freefall_loop"), TEXT("jump_land"), TEXT("semi_on"), TEXT("semi_off"),
        TEXT("melee_miss_01"), TEXT("melee_hit_01"), TEXT("sprint_in"), TEXT("sprint_loop"), TEXT("sprint_out"),
        TEXT("super_sprint_in"), TEXT("super_sprint_loop"), TEXT("super_sprint_out"),
        TEXT("ref_angled"), TEXT("ref_vertical"), TEXT("ref_prism"), TEXT("ref_canted")
    };
}
