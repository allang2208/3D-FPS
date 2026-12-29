#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;

// Single fixed rail on the receiver. All fitted variants use the same physical
// contact frame; only the local origin inside each device mesh is different.
namespace M249TacticalSeat
{
    inline constexpr const TCHAR* RailPath=TEXT("/Game/Weapons/TacticalDevices20260913/M249_R3/SM_M249_R3_RightRail");
    inline const FName RailTag(TEXT("M249.FixedRightRail"));
    FVector AnchorCM();
    FTransform Mount(const FString& Kind);
    FString DevicePath(const FString& Kind);
    void SetRail(USkeletalMeshComponent* Host,bool bInstall);
}
