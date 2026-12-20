param([Parameter(Mandatory)][string]$Batch,[Parameter(Mandatory)][string]$Source,[ValidateSet('surface','mesh')][string]$Mode='surface',[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/RedLaser_20261219/Model_R5'
$stage=Join-Path $Batch 'Stage'
$project=Join-Path $stage 'RL01Art.uproject'
New-Item -ItemType Directory -Force -Path "$stage/Content","$stage/Config",$work | Out-Null
if(!(Test-Path $project)){
    '{"FileVersion":3,"EngineAssociation":"5.8","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}' | Set-Content $project -Encoding ascii
    "[/Script/EngineSettings.GameMapsSettings]`nEditorStartupMap=/Engine/Maps/Entry`nGameDefaultMap=/Engine/Maps/Entry" | Set-Content "$stage/Config/DefaultEngine.ini" -Encoding ascii
}
$env:RL01_BATCH=(Resolve-Path $Batch).Path
$env:RL01_SOURCE=(Resolve-Path $Source).Path
$env:RL01_MODE=$Mode
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $project '-run=pythonscript' "-script=$root/Tools/Weapons/RedLaser_20261219/Game_R4/import_rl01.py" '-NullRHI' '-unattended' '-NoSplash' '-NoSound' '-NoP4' '-NoShaderCompile' '-NoLiveCoding' '-NoAutoSave' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT' "-abslog=$work/$Mode.log" '-stdout' *> "$work/$Mode-console.log"
if ($LASTEXITCODE -ne 0){Get-Content "$work/$Mode.log" -Tail 12;throw "Import exit $LASTEXITCODE"}
