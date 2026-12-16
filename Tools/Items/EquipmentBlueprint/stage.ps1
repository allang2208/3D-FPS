param(
    [string]$ArtRoot='F:/FPSGAMEData/ArtProduction',
    [string]$UeCmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$Cache='F:/FPSGAMEData/Caches/DerivedDataCache'
)
# Isolated art project with an empty Content root, no live project DLLs or junctions.
$ErrorActionPreference='Stop'
$batch=Join-Path $ArtRoot 'EquipmentBlueprint/20261212-V1'
$hostDir=Join-Path $batch 'FolioHost'
$projectFile=Join-Path $hostDir 'FolioHost.uproject'
$log=Join-Path $batch ('stage-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
[IO.Directory]::CreateDirectory((Join-Path $hostDir 'Content')) | Out-Null
[IO.Directory]::CreateDirectory((Join-Path $hostDir 'Config')) | Out-Null
if (!(Test-Path -LiteralPath $projectFile)) {
    [ordered]@{FileVersion=3;EngineAssociation='5.8';Plugins=@(
        @{Name='EditorScriptingUtilities';Enabled=$true},
        @{Name='PythonScriptPlugin';Enabled=$true}
    )} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $projectFile -Encoding utf8
}
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
$before=$env:FPS_FOLIO_HEADLESS
$oldStage=$env:FPS_FOLIO_STAGE
$oldRoot=$env:FPS_FOLIO_ART_ROOT
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    $env:FPS_FOLIO_HEADLESS='1'
    $env:FPS_FOLIO_STAGE='1'
    $env:FPS_FOLIO_ART_ROOT=$ArtRoot
    $task=Join-Path $PSScriptRoot 'import_ue.py'
    $params=@($projectFile,'-run=pythonscript',"-script=$task",'-unattended','-nullrhi','-nosplash',
        '-NoLiveCoding','-nosound','-nop4','-Multiprocess','-AssetGatherAll=false','-NoAssetRegistryCacheWrite',
        '-corelimit=4',"-LocalDataCachePath=$Cache","-ZenDataPath=$Cache/Zen",
        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Cache/VT","-abslog=$log")
    & $UeCmd @params *> "$log.stdout.txt"
    $exitCode=$LASTEXITCODE
    Write-Output "Isolated book import: $exitCode $log"
    Select-String -LiteralPath $log -Pattern 'FOLIO_|LogPython: Error|Error:' | Select-Object -Last 24 | ForEach-Object Line
    if ($exitCode -ne 0) { throw "FolioHost exited with $exitCode" }
} finally {
    $env:FPS_FOLIO_HEADLESS=$before
    $env:FPS_FOLIO_STAGE=$oldStage
    $env:FPS_FOLIO_ART_ROOT=$oldRoot
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
