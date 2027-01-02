// Runtime crash context enrichment, local symbol-path wiring, and readable crash summary writer.
#pragma once

#include "CoreMinimal.h"

struct FPSGAME_API FFPSCrashDiagnostics
{
    static void Startup();
    static void Shutdown();
    static void Tick();
};
