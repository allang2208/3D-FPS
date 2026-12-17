#pragma once
#include "CoreMinimal.h"
#include "Materials/MaterialInterface.h"
#include "Engine/StaticMesh.h"

namespace ClearwaterSamples
{
inline bool Enabled()
{
    static const bool Active=!FParse::Param(FCommandLine::Get(),TEXT("CWLegacy"));
    return Active && !IsRunningDedicatedServer();
}
inline UMaterialInterface* Load(const TCHAR* Label)
{
    const FString Path=FString::Printf(TEXT("/Game/Fluids/ClearwaterV2/%s.%s"),Label,Label);
    return LoadObject<UMaterialInterface>(nullptr,*Path);
}
inline UMaterialInterface* Surface(const FString& Id,UMaterialInterface* Fallback)
{
    if(!Enabled())return Fallback;
    if(auto* V2=Load(*Id))return V2;
    return Fallback;
}
inline UStaticMesh* JetMesh()
{
    return LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Fluids/ClearwaterV2/SM_CW2_Outflow.SM_CW2_Outflow"));
}
}
