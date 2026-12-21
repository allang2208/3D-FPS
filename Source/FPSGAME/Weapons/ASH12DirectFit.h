#pragma once

#include "ASH12Eclipse.h"
#include "Components/SkeletalMeshComponent.h"

namespace ASH12DirectFit
{
    inline int32 BodyIndex(const FString& Id)
    {
        return Id==ASH12Eclipse::Id?1:Id==ASH12Eclipse::RoseId?2:0;
    }
    inline int32 BodyIndex(const USkeletalMeshComponent* Host)
    {
        return ASH12Eclipse::InstalledOn(Host)?1:ASH12Eclipse::RoseOn(Host)?2:0;
    }
    inline FString RailPath(int32 Index)
    {
        if(!Index)return {};
        return FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_Rail_%d"),Index);
    }
    inline FString GripPath(int32 Index,const FString& Key)
    {
        if(!Index)return {};
        if(Key==TEXT("angled")||Key==TEXT("angled_foregrip"))
            return FString::Printf(TEXT("/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_ASH12_G%d"),Index);
        const TCHAR* Part=
            Key==TEXT("vertical")||Key==TEXT("vertical_foregrip")?TEXT("vertical"):
            Key==TEXT("tactical_vertical")||Key==TEXT("tactical_vertical_foregrip")?TEXT("tactical_vertical"):
            Key==TEXT("canted")||Key==TEXT("canted_foregrip")?TEXT("canted"):
            Key==TEXT("prism")||Key==TEXT("prism_handstop")?TEXT("prism"):nullptr;
        if(!Part)return {};
        return FString::Printf(TEXT("/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_ASH12_G%d_%s"),Index,Part);
    }

    FTransform SightFrame(const USkeletalMeshComponent* Mesh);
    void SetRail(USkeletalMeshComponent* Host,int32 Index);
}
