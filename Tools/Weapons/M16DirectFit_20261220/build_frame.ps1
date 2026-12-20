param([Parameter(Mandatory)][string]$Batch)
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$Batch/Frame/FitFrame.uproject").Path
$log=(Resolve-Path "$PSScriptRoot/../../../Work/M16DirectFit_20261220").Path
if($project -ne 'F:\FPSGAMEData\ArtProduction\M16DirectFit_20261220\Game_R3\Frame\FitFrame.uproject'){throw 'Frame project required'}
& 'E:/Program Files (x86)/UE_5.8/Engine/Build/BatchFiles/Build.bat' UnrealEditor Win64 Development "-Project=$project" "-Plugin=$Batch/Frame/Plugins/M16SeatTool/M16SeatTool.uplugin" -WaitMutex -NoEngineChanges -NoHotReload -NoUBTMakefiles "-Log=$log/frame-ubt.log" *> "$log/frame-build.log"
$code=$LASTEXITCODE
Get-Content "$log/frame-build.log" -Tail 10
if($code){throw "Tool build failed $code"}
