#pragma once
#include "Commandlets/Commandlet.h"
#include "HillsEntryPayloadCommandlet.generated.h"

/** Migrate the isolated production map copy; never runs gameplay or writes to the live map. */
UCLASS()
class UHillsEntryPayloadCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    UHillsEntryPayloadCommandlet();
    virtual int32 Main(const FString& Params) override;
};
