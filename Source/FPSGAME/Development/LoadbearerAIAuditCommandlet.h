#pragma once
#include "Commandlets/Commandlet.h"
#include "LoadbearerAIAuditCommandlet.generated.h"

// Transient world only. Never opens a project map or touches a save slot.
UCLASS()
class ULoadbearerAIAuditCommandlet final : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
