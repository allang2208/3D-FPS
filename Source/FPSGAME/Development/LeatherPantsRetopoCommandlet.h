#pragma once

#include "Commandlets/Commandlet.h"
#include "LeatherPantsRetopoCommandlet.generated.h"

/** Restricted to the RealisticCutV3 family. Writes staged packages under Work only. */
UCLASS()
class ULeatherPantsRetopoCommandlet final : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
