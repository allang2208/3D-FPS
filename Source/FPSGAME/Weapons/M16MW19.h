#pragma once

#include "CoreMinimal.h"
#include "M16AstralOrrery.h"
#include "M16DawnVerdict.h"

// Reviewed R1: every action includes the complete fitted hand, including
// release and regrasp. The tactical vertical has its own authored fingers.
namespace M16MW19
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/M16A2/MW19_R1");
    inline constexpr float ShotSeconds = .080f;
    inline constexpr float SegmentSeconds = .40f;
    inline constexpr float RecoverSeconds = .32f;

    inline FString Group(const FString& Body, const FString& Rail)
    {
        const TCHAR* Skin = Body == M16DawnVerdict::Id ? TEXT("DV")
            : Body == M16AstralOrrery::Id ? TEXT("AO") : TEXT("OT");
        const TCHAR* Grip = Rail == TEXT("angled_foregrip") ? TEXT("angled")
            : Rail == TEXT("vertical_foregrip") ? TEXT("vertical")
            : Rail == TEXT("tactical_vertical_foregrip") ? TEXT("tactical_vertical")
            : Rail == TEXT("canted_foregrip") ? TEXT("canted")
            : Rail == TEXT("prism_handstop") ? TEXT("prism") : TEXT("base");
        return FString::Printf(TEXT("%s_%s"), Skin, Grip);
    }

    inline FString Group(const TMap<FString,FString>& Parts)
    {
        return Group(Parts.FindRef(TEXT("body")), Parts.FindRef(TEXT("underbarrel")));
    }

    inline FString Path(const FString& Profile, const TCHAR* Clip, bool bExtended=false)
    {
        const bool bReload = !FCString::Strcmp(Clip,TEXT("reload")) || !FCString::Strcmp(Clip,TEXT("reload_empty"));
        const FString Stem=FString::Printf(TEXT("A_M16_%s_%s%s"), *Profile, Clip, bExtended && bReload ? TEXT("_ext") : TEXT(""));
        return FString::Printf(TEXT("%s/%s/%s.%s"), Root, *Profile, *Stem, *Stem);
    }
}
