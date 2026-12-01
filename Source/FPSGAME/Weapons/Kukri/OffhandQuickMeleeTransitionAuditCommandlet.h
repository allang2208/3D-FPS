#pragma once
#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "OffhandQuickMeleeTransitionAuditCommandlet.generated.h"

/**
 * Headless UE5 (-NullRHI) continuity audit for mixed main-hand (Pistol / Staff / Torch)
 * + off-hand blade/hatchet quick-melee entry, recovery, and cancel transitions.
 */
UCLASS()
class FPSGAME_API UOffhandQuickMeleeTransitionAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
