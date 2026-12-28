#include "Modules/ModuleManager.h"
#include "HAL/PlatformProcess.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Serialization/AsyncPackageLoader.h"

// The uncooked Win64 game host creates its package loader before the default
// game module starts. A source skeletal mesh can take hundreds of ms to
// deserialize in one export, irrespective of the per-tick streaming budget.
class FFPSGameStreamingModule final : public IModuleInterface
{
public:
    virtual void StartupModule() override
    {
#if WITH_EDITOR && PLATFORM_WINDOWS
        const TCHAR* Cmd = FCommandLine::Get();
        FString Commandlet;
        if ((!FParse::Param(Cmd, TEXT("game")) && !FParse::Param(Cmd, TEXT("server"))) ||
            FParse::Value(Cmd, TEXT("-run="), Commandlet) || FParse::Param(Cmd, TEXT("editor")) ||
            !FPlatformProcess::SupportsMultithreading() || FParse::Param(Cmd, TEXT("onethread")) ||
            FParse::Param(Cmd, TEXT("NoAsyncLoadingThread")) || FParse::Param(Cmd, TEXT("NoAsyncLoading")) ||
            FParse::Param(Cmd, TEXT("AsyncLoadingThread")) || FParse::Param(Cmd, TEXT("FPSNoThreadedLoading")))
        {
            return;
        }
        // Only move package serialization. Preserve UE's per-object PostLoad
        // policy and leave editor, cook, commandlets and cooked builds alone.
        FAsyncLoadingThreadSettings::Get().bAsyncLoadingThreadEnabled = true;
        UE_LOG(LogTemp, Display, TEXT("FPSGameStreaming: enabled standalone package loading thread"));
#endif
    }
};

IMPLEMENT_MODULE(FFPSGameStreamingModule, FPSGameStreaming)
