#pragma once
#include "CoreMinimal.h"

class AActor;
class USkeletalMeshComponent;
class UStaticMeshComponent;

namespace Super90RearGripAssets
{
// Super90 retired independent rear grip replacements (aligned with M870 factory integral grip/stock neck).
inline bool Supports(const FString&)
{
    return false;
}
inline FString MeshPath(const FString&)
{
    return FString();
}
UStaticMeshComponent* Configure(AActor* Owner,USkeletalMeshComponent* Host,
    UStaticMeshComponent* Existing,const FString& Variant,bool Enabled);
}
