param(
    [string]$EngineRoot='E:/Program Files (x86)/UE_5.8',
    [string]$ProductionRoot='F:/FPSGAMEData/ArtProduction',
    [string]$CacheRoot='F:/FPSGAMEData/Caches/DerivedDataCache'
)
$ErrorActionPreference='Stop'
# One V3 lease for this operation, including all dependent peers.
. "$PSScriptRoot/../../Tools/Build/BuildWindow.ps1"
if (!(Get-FpsV3Parent)) {
    & "$PSScriptRoot/../../Tools/Build/Invoke-QueuedTask.ps1" -Kind Commandlet -ScriptPath $PSCommandPath -Parameters $PSBoundParameters -Remaining $args -RequiredMB 8192 -MaxActions 16
    exit $LASTEXITCODE
}

$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$batch=Join-Path $ProductionRoot ('BallisticTracerCapsule/PulseB16-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
$hostDir=Join-Path $batch 'Host'
$folder='Content/Weapons/GunplayFX'
$staged=Join-Path $hostDir $folder
$live=Join-Path $root $folder
$names='M_BallisticPulseB16','M_BallisticPulseB16Halo'
New-Item -ItemType Directory -Path $staged | Out-Null
foreach($template in 'M_BallisticTracerCapsuleV15','M_BallisticTracerCapsuleHaloV15'){
    Copy-Item -LiteralPath (Join-Path $live "$template.uasset") -Destination $staged
}
$project=Join-Path $hostDir 'PulseB16.uproject'
'{"FileVersion":3,"EngineAssociation":"5.8","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}' |
    Set-Content -LiteralPath $project -Encoding utf8NoBOM
$env:FPSGAME_PULSE_B16_SOURCE=$root
$env:FPSGAME_PULSE_B16_BATCH=$batch
$script=Join-Path $PSScriptRoot 'build_tracer_pulse_b16.py'
Write-Output $batch
& (Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe') $project -run=pythonscript "-script=$script" -NullRHI -unattended -nop4 -NoSound -nosplash -NoLiveCoding -NoCrashDialog -NoAutoSDK -NoTurnkey -Multiprocess -CoreLimit=4 "-abslog=$batch/material.log" "-LocalDataCachePath=$CacheRoot" "-ZenDataPath=$CacheRoot/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$CacheRoot/VT" -stdout -FullStdOutLogOutput 2>&1 |
    ForEach-Object { if($_ -match 'PULSE_B16_SAVED|LogPython: Error|Fatal error|Commandlet took'){"$_"} }
if($LASTEXITCODE -ne 0){throw "Authoring failed with exit code $LASTEXITCODE"}
$info=Get-Content -LiteralPath (Join-Path $batch 'authored.json') -Raw | ConvertFrom-Json
foreach($name in $names){
    if(Test-Path -LiteralPath (Join-Path $live "$name.uasset")){throw "Package already exists: $name"}
}
foreach($name in $names){
    [IO.File]::Copy((Join-Path $staged "$name.uasset"),(Join-Path $live "$name.uasset"),$false)
}
$info | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $batch 'published.json') -Encoding utf8NoBOM
Write-Output "PULSE_B16_PUBLISHED $batch"
