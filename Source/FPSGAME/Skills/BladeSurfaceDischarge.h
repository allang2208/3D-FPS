#pragma once

#include "CoreMinimal.h"

class UActorComponent;
class USceneComponent;
class UStaticMesh;
class UNiagaraSystem;
struct FBladeSurfaceState;

namespace BladeSurfaceDischarge
{
    // False while streaming or for an unprofiled tool: the prior visual stays available.
    bool Update(TSharedPtr<FBladeSurfaceState>& State,UActorComponent& Driver,
        USceneComponent& Anchor,UStaticMesh* Blade,UNiagaraSystem* Magic,float Age,float Length);
    void Clear(TSharedPtr<FBladeSurfaceState>& State);
}
