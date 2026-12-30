#pragma once
#include "Commandlets/Commandlet.h"
#include "GrizzlyHabitatAuditCommandlet.generated.h"

/** Read the serialized forest map into a metre grid. No gameplay, edits or package saves. */
UCLASS()
class UGrizzlyHabitatAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    UGrizzlyHabitatAuditCommandlet();
    virtual int32 Main(const FString& Params) override;
};
