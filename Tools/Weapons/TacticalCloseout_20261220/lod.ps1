param([string]$Mode='lod_ue',[string]$Result='lod',[string]$Subset='')
$ErrorActionPreference='Stop'
$EngineRoot='E:/Program Files (x86)/UE_5.8'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work="$root/Work/TacticalCloseout_20261220"
$env:TACTICAL_AUDIT='F:/FPSGAMEData/ArtProduction/TacticalCloseout_20261220'
$env:SCRIPT_ROOT=$PSScriptRoot
$env:TACTICAL_RESULT=$Result
if($Subset){$env:TACTICAL_READ_LIST="$env:TACTICAL_AUDIT/$Subset"}
$hostproject="$env:TACTICAL_AUDIT/LodHost/TacticalLods.uproject"
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $hostproject '-run=pythonscript' "-script=$PSScriptRoot/$Mode.py" '-NullRHI' '-unattended' '-NoSplash' '-NoSound' '-NoP4' '-NoShaderCompile' '-NoLiveCoding' '-NoAutoSave' '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[Zen.AutoLaunch]:DataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' "-abslog=$work/$Result.log" '-stdout' *> "$work/$Result-console.log"
$code=$LASTEXITCODE
Get-Content "$work/$Result.log" -Tail 9
if ($code -ne 0){throw "$Mode exit $code"}
