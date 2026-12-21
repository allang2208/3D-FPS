#pragma once
#include "CoreMinimal.h"
#include "M16AstralOrrery.h"
#include "M16DawnVerdict.h"

namespace M16DirectFit
{
    inline int32 BodyIndex(const FString& Body)
    {
        return Body == M16AstralOrrery::Id ? 2 : Body == M16DawnVerdict::Id ? 1 : 0;
    }
    inline int32 BodyIndex(const USkeletalMeshComponent* Host)
    {
        return M16AstralOrrery::InstalledOn(Host) ? 2 : M16DawnVerdict::InstalledOn(Host) ? 1 : 0;
    }
    inline FString Path(int32 Index, const TCHAR* Type)
    {
        return FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_%d_%s"),Index,Type);
    }
    inline FString Grip(int32 Index, const FString& Key)
    {
        if(Key==TEXT("angled") || Key==TEXT("angled_foregrip"))return FString::Printf(TEXT("/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_M16_R3_%d"),Index);
        if(Key==TEXT("canted") || Key==TEXT("canted_foregrip"))return Path(Index,TEXT("canted"));
        if(Key==TEXT("prism") || Key==TEXT("prism_handstop"))return Path(Index,TEXT("prism"));
        if(Key==TEXT("vertical") || Key==TEXT("vertical_foregrip"))return Path(Index,TEXT("vertical"));
        if(Key==TEXT("tactical_vertical") || Key==TEXT("tactical_vertical_foregrip"))return Path(Index,TEXT("tactical_vertical"));
        return {};
    }
}
