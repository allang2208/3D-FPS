param([ValidateSet('Spring','Stream')][string]$Scene='Spring',[ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Run='Pair1',[switch]$RefreshDLL)
$ErrorActionPreference='Stop'
$project=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$hostRoot=Join-Path $project 'Work/WaterV2/Stage'
$path="F:/FPSGAMEData/ArtReviews/ClearwaterV2/20261217/$Run/$Scene"
if(Test-Path "$path/frames.csv"){throw "Preserving completed capture $path"}
New-Item -ItemType Directory -Force -Path $path|Out-Null
if($RefreshDLL){
    Copy-Item -LiteralPath "$project/Binaries/Win64/UnrealEditor-FPSGAME.dll" -Destination "$hostRoot/Binaries/Win64/UnrealEditor-FPSGAME.dll" -Force
    Copy-Item -LiteralPath "$project/Binaries/Win64/UnrealEditor.modules" -Destination "$hostRoot/Binaries/Win64/UnrealEditor.modules" -Force
}
$map='/Game/GameMaps/Design/L_HedgeMaze_Subject'
$extra=@()
if ($Scene -eq 'Stream'){$map='/Game/GameMaps/L_ForestPathVillage';$extra=@('-CWCreek','-HillsNewWorld','-HillsSeed=73109')}
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' "$hostRoot/FPSGAME.uproject" $map -game -ClearwaterNoMenu -SkipStartupMenu -ColdSteelProfile=CW2WaterSample -DDC=InstalledNoZenLocalFallback -RenderOffscreen -d3d12 -sm6 -windowed -ResX=1600 -ResY=900 -ForceRes -noVSync -NoSound -unattended -NoSplash -NoScreenMessages -nop4 -NoLiveCoding -NoAutoRecompile -NoAutoSDK -nosourcecontrol -NoAssetRegistryCacheWrite -NoSteam -NoCrashDialog -DisablePlugins=SemanticSearch -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache -ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT' "-abslog=$path/game.log" -CWReview "-CWOut=$path" '-ExecCmds=r.VSync 0,t.MaxFPS 0,r.DynamicRes.OperationMode 0,r.ScreenPercentage 100,fps.Test.ClearwaterPair' @extra
exit $LASTEXITCODE
