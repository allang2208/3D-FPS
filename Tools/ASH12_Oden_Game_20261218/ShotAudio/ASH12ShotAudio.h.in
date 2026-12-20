#pragma once

#include "CoreMinimal.h"
#include "ASH12WeaponAssets.h"

// Owner and network events use the same take ID. World emitters render the
// corresponding mono master without a second random draw or an extra voice.
namespace ASH12ShotAudio
{
    inline constexpr int32 NormalCount = 4;
    inline constexpr int32 SuppressedCount = 6;

    inline FString Path(bool bQuiet, int32 Number, bool bWorld = false)
    {
        if (!bQuiet && Number == 1 && !bWorld) return ASH12WeaponAssets::FireSoundPath;
        const FString Stem = FString::Printf(TEXT("S_Oden_%s_%02d%s"),
            bQuiet ? TEXT("Suppressed") : TEXT("Fire"), Number, bWorld ? TEXT("_World") : TEXT(""));
        return FString::Printf(TEXT("/Game/Weapons/ASH12/Oden_R1/Shots/%s.%s"), *Stem, *Stem);
    }

    inline FSoftObjectPath WorldPath(const FSoftObjectPath& OwnerPath)
    {
        static const TMap<FSoftObjectPath, FSoftObjectPath> Pairs = []
        {
            TMap<FSoftObjectPath, FSoftObjectPath> Map;
            for (bool bQuiet : {false, true})
            {
                const int32 Count = bQuiet ? SuppressedCount : NormalCount;
                for (int32 N = 1; N <= Count; ++N)
                    Map.Add(FSoftObjectPath(Path(bQuiet, N)), FSoftObjectPath(Path(bQuiet, N, true)));
            }
            return Map;
        }();
        if (const FSoftObjectPath* Match = Pairs.Find(OwnerPath)) return *Match;
        return OwnerPath; // Handling, magazine and other cues are already spatial.
    }
}
