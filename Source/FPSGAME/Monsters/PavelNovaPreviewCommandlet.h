#pragma once

#include "Commandlets/Commandlet.h"
#include "PavelNovaPreviewCommandlet.generated.h"

/** Opt-in offscreen capture for the crystal nova animation and VFX. */
UCLASS()
class UPavelNovaPreviewCommandlet : public UCommandlet
{
	GENERATED_BODY()
	virtual int32 Main(const FString& Params) override;
};
