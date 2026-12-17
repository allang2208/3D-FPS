#pragma once
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

// Presentation and debug travel must not pick a remote connection on a
// listen server or use a remote player as the camera on a headless host.
namespace WaterLocalView
{
inline APlayerController* Controller(const UWorld* World)
{
    if(!World || World->GetNetMode()==NM_DedicatedServer)return nullptr;
    for(auto It=World->GetPlayerControllerIterator();It;++It)
        if(auto* PC=It->Get();PC&&PC->IsLocalController())return PC;
    return nullptr;
}
}
