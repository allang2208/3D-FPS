#pragma once

#include "Commandlets/Commandlet.h"
#include "EntityContactAuditCommandlet.generated.h"

/**
 * Headless UE 5.8 quantitative acceptance audit for Phase 1 Player <-> Monster
 * Anti-Interpenetration & Contact Governance (Layers 1-4 across all 4 pilot families).
 */
UCLASS()
class UEntityContactAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
