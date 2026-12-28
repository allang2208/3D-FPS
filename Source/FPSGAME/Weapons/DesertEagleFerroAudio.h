#pragma once
#include "CoreMinimal.h"

// The shot event carries the first-person path. Receivers resolve the mono asset locally.
namespace DesertEagleFerroAudio
{
    inline constexpr const TCHAR* Owner = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Audio/S_Ferro_HeavyHammer_1P.S_Ferro_HeavyHammer_1P");
    inline constexpr const TCHAR* World = TEXT("/Game/Weapons/DesertEagle/FerroMKIV_20261228/Audio/S_Ferro_HeavyHammer_3P.S_Ferro_HeavyHammer_3P");
    inline const FSoftObjectPath& OwnerPath()
    {
        static const FSoftObjectPath Path(Owner);
        return Path;
    }
}
