param(
    [Parameter(Mandatory)][string]$Batch,
    [Parameter(Mandatory)][string]$Source,
    [ValidateSet('surface','mesh','all')][string]$Mode = 'all',
    [string]$EngineRoot = 'E:/Program Files (x86)/UE_5.8'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../../../..").Path
$work = Join-Path $root 'Work/PanoramicRedDot_20261220/Game_R3'
$stage = Join-Path $Batch 'Stage'
$project = Join-Path $stage 'RDArt.uproject'
New-Item -ItemType Directory -Force -Path "$stage/Content","$stage/Config",$work | Out-Null
if (!(Test-Path $project)) {
    '{"FileVersion":3,"EngineAssociation":"5.8","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}' | Set-Content $project -Encoding ascii
    "[/Script/EngineSettings.GameMapsSettings]`nEditorStartupMap=/Engine/Maps/Entry`nGameDefaultMap=/Engine/Maps/Entry" | Set-Content "$stage/Config/DefaultEngine.ini" -Encoding ascii
}
$env:RD_BATCH = (Resolve-Path $Batch).Path
$env:RD_SOURCE = (Resolve-Path $Source).Path
$env:RD_MODE = $Mode
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $project '-run=pythonscript' "-script=$PSScriptRoot/import_rd01.py" '-NullRHI' '-unattended' '-NoSplash' '-NoSound' '-NoP4' '-NoShaderCompile' '-NoLiveCoding' '-NoAutoSave' '-Multiprocess' '-NoAssetRegistryCacheWrite' '-NoTurnkey' '-NoAutoSDK' '-NoCrashDialog' '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT' "-abslog=$work/stage-$Mode.log" '-stdout' *> "$work/stage-$Mode-console.log"
if ($LASTEXITCODE -ne 0) {
    Get-Content "$work/stage-$Mode.log" -Tail 30
    throw "RD01 Import exit $LASTEXITCODE"
}
Write-Host "PanoramicRedDot Stage ($Mode) OK"
