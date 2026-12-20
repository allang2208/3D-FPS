param([Parameter(Mandatory)][string]$Source,[ValidateSet('all','rig','light','carbon','argent','contact')][string]$Mode='all',[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work=Join-Path $root 'Work/QBZ191TacticalSeat_20261219'
$env:QZ_SRC=(Resolve-Path $Source).Path
$env:QZ_BATCH=(Resolve-Path "$Source/..").Path
$env:QZ_MODE=$Mode
$env:QZ_TOOLS=$PSScriptRoot
$env:QZ_PROJECT=$root
$hostproject=Join-Path $env:QZ_BATCH 'Stage/QBZ191Art.uproject'
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $hostproject '-run=pythonscript' "-script=$PSScriptRoot/author_ue.py" '-NullRHI' '-unattended' '-NoSplash' '-NoSound' '-NoP4' '-NoShaderCompile' '-NoLiveCoding' '-NoAutoSave' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[Zen.AutoLaunch]:DataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' "-abslog=$work/$Mode.log" '-stdout' *> "$work/$Mode-console.log"
$code=$LASTEXITCODE
Get-Content "$work/$Mode.log" -Tail 9
if ($code -ne 0){throw "$Mode exit $code"}
