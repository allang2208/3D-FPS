#pragma once
#include "Commandlets/Commandlet.h"
#include "HandBrainSealAuditCommandlet.generated.h"

/** Transient combat scene only. No game map, player profile or save slot. */
UCLASS()
class UHandBrainSealAuditCommandlet final : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
