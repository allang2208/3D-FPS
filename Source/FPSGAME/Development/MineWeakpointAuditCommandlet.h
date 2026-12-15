#pragma once

#include "Commandlets/Commandlet.h"
#include "MineWeakpointAuditCommandlet.generated.h"

/** Opt-in inspection of mine hit regions. Does not launch a map or write assets. */
UCLASS()
class UMineWeakpointAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
