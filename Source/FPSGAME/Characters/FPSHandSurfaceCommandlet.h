#pragma once
#include "Commandlets/Commandlet.h"
#include "FPSHandSurfaceCommandlet.generated.h"

/** Offline first-person arm surface exchange. Output packages are staged outside Content. */
UCLASS()
class UFPSHandSurfaceCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
