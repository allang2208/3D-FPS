param([Parameter(Mandatory)][string]$Source,[ValidateSet('surface','rig')][string]$Mode='surface',[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/M4TacticalSeat_20261219/EnergyGame_R6'
$env:EA6_SRC=(Resolve-Path $Source).Path
$env:EA6_BATCH=(Resolve-Path "$Source/../../Game_R6").Path
$env:EA6_MODE=$Mode
$env:EA6_TOOLS=$PSScriptRoot
$env:EA6_PROJECT=$root
$hostproject=Join-Path $env:EA6_BATCH 'Stage/EnergyArt.uproject'
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $hostproject '-run=pythonscript' "-script=$PSScriptRoot/author_ue.py" '-NullRHI' '-unattended' '-NoSplash' '-NoSound' '-NoP4' '-NoShaderCompile' '-NoLiveCoding' '-NoAutoSave' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[Zen.AutoLaunch]:DataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' "-abslog=$work/$Mode.log" '-stdout' *> "$work/$Mode-console.log"
$code=$LASTEXITCODE
Get-Content "$work/$Mode.log" -Tail 9
if ($code -ne 0){throw "$Mode exit $code"}
