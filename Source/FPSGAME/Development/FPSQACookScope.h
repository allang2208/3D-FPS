#pragma once

#if WITH_EDITOR
#include "CoreMinimal.h"

namespace FPSQACookScope
{
    FDelegateHandle Install();
    void Remove(FDelegateHandle Handle);
}
#endif
