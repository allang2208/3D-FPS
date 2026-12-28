#pragma once
#include "Commandlets/Commandlet.h"
#include "FPSArmMotionAuditCommandlet.generated.h"

/** Captures first-person data model keys, without modifying sequences or saving packages. */
UCLASS()
class UFPSArmMotionAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
