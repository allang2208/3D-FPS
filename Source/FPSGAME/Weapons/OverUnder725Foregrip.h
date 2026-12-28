#pragma once

#include "OverUnder725Assets.h"
#include "Super90ForegripAssets.h"

namespace OverUnder725
{
inline const FName ForearmBone(TEXT("tag_guard_attach"));
inline FString GripPath(const FString& Variant)
{
    const FString Family=Super90ForegripAssets::Family(Variant);
    if(Family.IsEmpty())return {};
    return FString::Printf(TEXT("%s/Foregrips/SM_725_%s.SM_725_%s"),Root,*Family,*Family);
}
inline FString GripReference(const TCHAR* Family)
{
    return FString::Printf(TEXT("%s/Foregrips/A_725_grip_%s.A_725_grip_%s"),Root,Family,Family);
}
UStaticMeshComponent* MountGrip(AActor* Owner,USkeletalMeshComponent* Gun,
    UStaticMeshComponent* Existing,const FString& Option,bool bSelected);
}
