# Compile the independent character module in a private FPSGAMEEditor build host.
# Production Editor/game DLLs and shared intermediate outputs are never replaced.
param([string]$Engine='E:/Program Files (x86)/UE_5.8/Engine',
      [string]$Batch='F:/FPSGAMEData/ArtProduction/Afternoon/Tideline/R3')
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../../..").Path
$stage="$Batch/Host"
$plugin="$stage/Plugins/AfternoonTraveler"
$live="$root/Plugins/AfternoonTraveler"
New-Item -ItemType Directory -Force -Path "$plugin/Resources","$stage/Source/FPSGAME","$plugin/Source","$Batch/Logs"|Out-Null
Copy-Item -LiteralPath "$root/SourceAssets/Afternoon/Tideline/R3/Fx/TideR3.bin" -Destination "$plugin/Resources" -Force
$desc="$live/AfternoonTraveler.uplugin"
Copy-Item -LiteralPath $desc -Destination "$plugin/AfternoonTraveler.uplugin" -Force
Copy-Item -Path "$live/Source/*" -Destination "$plugin/Source" -Recurse -Force
# This host has a stub FPSGAME module only. Keep the Editor ABI but do not
# import unrelated game modules (including the Win64 streaming module).
Set-Content -LiteralPath "$stage/Source/FPSGAMEEditor.Target.cs" -Encoding UTF8 -Value @'
using UnrealBuildTool;
public class FPSGAMEEditorTarget : TargetRules
{
    public FPSGAMEEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("FPSGAME");
    }
}
'@
Set-Content -LiteralPath "$stage/FPSGAME.uproject" -Encoding UTF8 -Value '{"FileVersion":3,"EngineAssociation":"5.8","Modules":[{"Name":"FPSGAME","Type":"Runtime"}],"Plugins":[{"Name":"AfternoonTraveler","Enabled":true}]}'
Set-Content -LiteralPath "$stage/Source/FPSGAME/FPSGAME.Build.cs" -Encoding UTF8 -Value 'using UnrealBuildTool; public class FPSGAME:ModuleRules { public FPSGAME(ReadOnlyTargetRules Target):base(Target){PCHUsage=PCHUsageMode.UseExplicitOrSharedPCHs;PrivateDependencyModuleNames.AddRange(new[]{"Core","CoreUObject","Engine"});} }'
Set-Content -LiteralPath "$stage/Source/FPSGAME/FPSGAME.cpp" -Encoding UTF8 -Value @('#include "CoreMinimal.h"','IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl,FPSGAME,"FPSGAME");')
$log="$Batch/Logs/Build-"+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log'
& "$Engine/Build/BatchFiles/Build.bat" FPSGAMEEditor Win64 Development "-Project=$stage/FPSGAME.uproject" -WaitMutex -NoHotReload -NoHotReloadFromIDE -MaxParallelActions=4 "-Log=$log"
if($LASTEXITCODE){throw "Build failed. See $log"}
$manifest=Get-Content -LiteralPath "$plugin/Binaries/Win64/UnrealEditor.modules" -Raw|ConvertFrom-Json
$main=Get-Content -LiteralPath "$root/Binaries/Win64/UnrealEditor.modules" -Raw|ConvertFrom-Json
if($manifest.BuildId -ne $main.BuildId -or $manifest.Modules.AfternoonTraveler -ne 'UnrealEditor-AfternoonTraveler.dll'){throw 'Build ID or output module mismatch'}
Write-Output "Tide module built"
