param([Parameter(Mandatory)][string]$Source,[ValidateSet('all','rig','grips','lights','read_lamps','extract','contact','factory','em')][string]$Mode='all',[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work=Join-Path $root 'Work/A762TacticalSeat_20261219'
$env:A7_SRC=(Resolve-Path $Source).Path
$env:A7_BATCH=(Resolve-Path "$Source/..").Path
$env:A7_MODE=$Mode
$env:A7_TOOLS=$PSScriptRoot
$env:A7_PROJECT=$root
$hostproject=Join-Path $env:A7_BATCH 'Stage/A762SeatArt.uproject'
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $hostproject '-run=pythonscript' "-script=$PSScriptRoot/author_ue.py" '-NullRHI' '-unattended' '-NoSplash' '-NoSound' '-NoP4' '-NoShaderCompile' '-NoLiveCoding' '-NoAutoSave' '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[Zen.AutoLaunch]:DataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' "-abslog=$work/$Mode.log" '-stdout' *> "$work/$Mode-console.log"
$code=$LASTEXITCODE
Get-Content "$work/$Mode.log" -Tail 9
if ($code -ne 0){throw "$Mode exit $code"}
