#pragma once
#include "Commandlets/Commandlet.h"
#include "AstralEclipseAuditCommandlet.generated.h"

UCLASS()
class UAstralEclipseAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};
