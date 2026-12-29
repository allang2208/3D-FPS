#pragma once
#include "Commandlets/Commandlet.h"
#include "MonsterThreatAuditCommandlet.generated.h"

/** Opt-in authority-side decision checks, no network driver or project map. */
UCLASS()
class UMonsterThreatAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
