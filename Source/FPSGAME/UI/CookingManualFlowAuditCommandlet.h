#pragma once
#include "Commandlets/Commandlet.h"
#include "CookingManualFlowAuditCommandlet.generated.h"

/** Opt-in, offscreen D3D12 visual & interaction audit for the 3D Cooking Manual reader (isolated audit profile). */
UCLASS()
class UCookingManualFlowAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
