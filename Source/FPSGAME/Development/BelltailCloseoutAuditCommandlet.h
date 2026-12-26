#pragma once
#include "Commandlets/Commandlet.h"
#include "BelltailCloseoutAuditCommandlet.generated.h"

/** Explicit headless audit for the serpent's historical body hit geometry; no map, save or network port. */
UCLASS()
class UBelltailCloseoutAuditCommandlet : public UCommandlet
{
	GENERATED_BODY()
public:
	virtual int32 Main(const FString& Params) override;
};
