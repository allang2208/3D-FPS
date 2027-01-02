// FPSGAME primary module.

#include "FPSGAME.h"

#include "Diagnostics/FPSCrashDiagnostics.h"
#include "Diagnostics/FPSLoadHitchProbe.h"
#include "Diagnostics/FPSNiagaraSceneLifecycle.h"
#include "Diagnostics/FPSGameSceneLifecycle.h"
#include "WorldGeneration/TemperateHillsCompatibility.h"

#include "Containers/Ticker.h"
#include "Modules/ModuleManager.h"
#if defined(FPS_QA_BUILD) && FPS_QA_BUILD
#include "Multiplayer/FPSQARelease.h"
#endif
#if WITH_EDITOR
#include "Development/FPSQACookScope.h"
#endif

namespace
{
    FTSTicker::FDelegateHandle GLoadHitchTicker;

    bool TickLoadHitchProbe(float /*DeltaTime*/)
    {
        FFPSLoadHitchProbe::Tick();
        FFPSCrashDiagnostics::Tick();
        return true; // keep ticking for the module's lifetime
    }
}

class FFPSGAMEModule : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        FDefaultGameModuleImpl::StartupModule();
        TemperateHillsCompatibility::Register();
#if defined(FPS_QA_BUILD) && FPS_QA_BUILD
        FPSQARelease::Register();
#endif
#if WITH_EDITOR
        QACookHandle = FPSQACookScope::Install();
#endif

        // NOTE: no shader directory registration here on purpose.
        //
        // The engine already maps the virtual directory "/Project" onto <ProjectDir>/Shaders,
        // in LaunchEngineLoop.cpp:
        //
        //     const FString ProjectShaderPath = FPaths::Combine(FPaths::ProjectDir(), TEXT("Shaders"));
        //     if (FPaths::DirectoryExists(ProjectShaderPath))
        //         AddShaderSourceDirectoryMapping(TEXT("/Project"), ProjectShaderPath);
        //
        // An earlier version of this file mapped "/Project" to Source/Shaders instead. Because
        // AddShaderSourceDirectoryMapping does not overwrite an existing entry, that call
        // silently did nothing, and the engine's own mapping won -- so materials that
        // `#include "/Project/ClearwaterWaves.ush"` failed with
        //     File '/Project/ClearwaterWaves.ush' not found
        // and UE fell back to the Default Material. The include file lives at
        // <ProjectDir>/Shaders/ClearwaterWaves.ush; see Tools/Fluids/clearwater_generate_nodes.py.
        FFPSCrashDiagnostics::Startup();
        FFPSLoadHitchProbe::Startup();
        FFPSNiagaraSceneLifecycle::Startup();
        FFPSGameSceneLifecycle::Startup();
        GLoadHitchTicker = FTSTicker::GetCoreTicker().AddTicker(
            FTickerDelegate::CreateStatic(&TickLoadHitchProbe));
    }

    virtual void ShutdownModule() override
    {
#if WITH_EDITOR
        FPSQACookScope::Remove(QACookHandle);
#endif
        FFPSGameSceneLifecycle::Shutdown();
        FFPSNiagaraSceneLifecycle::Shutdown();
        if (GLoadHitchTicker.IsValid())
        {
            FTSTicker::GetCoreTicker().RemoveTicker(GLoadHitchTicker);
            GLoadHitchTicker.Reset();
        }
        FFPSLoadHitchProbe::Shutdown();
        FFPSCrashDiagnostics::Shutdown();
        FDefaultGameModuleImpl::ShutdownModule();
    }
#if WITH_EDITOR
private:
    FDelegateHandle QACookHandle;
#endif
};

IMPLEMENT_PRIMARY_GAME_MODULE(FFPSGAMEModule, FPSGAME, "FPSGAME");
