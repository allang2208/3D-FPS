#pragma once

#include "Commandlets/Commandlet.h"
#include "WearableSectionBindingsCommandlet.generated.h"

/** Read only the skeletal meshes named in a private Work directory. Never save packages. */
UCLASS()
class UWearableSectionBindingsCommandlet final : public UCommandlet
{
    GENERATED_BODY()

public:
    virtual int32 Main(const FString& Params) override;
};
