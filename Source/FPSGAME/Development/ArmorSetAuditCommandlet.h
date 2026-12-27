#pragma once
#include "Commandlets/Commandlet.h"
#include "ArmorSetAuditCommandlet.generated.h"

/** Explicit headless checks on an isolated profile and its guest shadow. No map or live socket. */
UCLASS()
class UArmorSetAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
