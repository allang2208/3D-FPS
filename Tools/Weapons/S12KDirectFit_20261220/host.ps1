param([Parameter(Mandatory)][string]$Source,[ValidateSet('input','devices','grips','bodies','repair')][string]$Mode='input',[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work=Join-Path $root 'Work/S12KDirectFit_20261220'
$env:LOCK_SRC=(Resolve-Path $Source).Path
$env:LOCK_BATCH=(Resolve-Path "$Source/..").Path
$env:LOCK_MODE=$Mode
$env:LOCK_TOOLS=$PSScriptRoot
$env:LOCK_PROJECT=$root
$hostproject=Join-Path $env:LOCK_BATCH 'Stage/S12KDirect.uproject'
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $hostproject '-run=pythonscript' "-script=$PSScriptRoot/author_ue.py" '-NullRHI' '-unattended' '-NoSplash' '-NoSound' '-NoP4' '-NoShaderCompile' '-NoLiveCoding' '-NoAutoSave' '-NoTurnkey' '-NoAutoSDK' '-Multiprocess' '-NoAssetRegistryCacheWrite' '-NoCrashDialog' '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[Zen.AutoLaunch]:DataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' "-abslog=$work/$Mode.log" '-stdout' *> "$work/$Mode-console.log"
$code=$LASTEXITCODE
Get-Content "$work/$Mode.log" -Tail 9
if ($code -ne 0){throw "$Mode exit $code"}
