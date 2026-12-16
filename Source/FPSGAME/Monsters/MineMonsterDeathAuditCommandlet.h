#pragma once

#include "Commandlets/Commandlet.h"
#include "MineMonsterDeathAuditCommandlet.generated.h"

/**
 * Headless UE 5.8 forensic audit of all mine dungeon & recent monsters'
 * PhysicsAssets and live Chaos death ragdoll settlement (standalone + thin-floor).
 */
UCLASS()
class UMineMonsterDeathAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
