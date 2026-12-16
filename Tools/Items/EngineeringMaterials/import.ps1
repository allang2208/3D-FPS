param(
    [string] $ArtRoot = 'F:/FPSGAMEData/ArtProduction',
    [string] $Batch = '20261212-V2',
    [string] $UnrealCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$logDir = Join-Path $projectRoot 'Work/EngineeringMaterials'
[IO.Directory]::CreateDirectory($logDir) | Out-Null
$log = Join-Path $logDir ('import-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
$lock = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
$oldSource = $env:ENGINEERING_SOURCE
$oldBatch = $env:ENGINEERING_BATCH
try {
    try { $held = $lock.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    $env:ENGINEERING_SOURCE = Join-Path $ArtRoot "SourceAssets/Items/EngineeringMaterials/$Batch"
    $env:ENGINEERING_BATCH = Join-Path $ArtRoot "EngineeringMaterials/$Batch"
    $project = Join-Path $projectRoot 'FPSGAME.uproject'
    $script = Join-Path $PSScriptRoot 'import_ue.py'
    $ueArgs = @($project, '-run=pythonscript', "-script=$script", '-unattended', '-NullRHI',
        '-nop4', '-nosplash', '-nosound', '-NoLiveCoding', '-NoAssetRegistryCacheWrite', "-abslog=$log")
    & $UnrealCmd @ueArgs *> "$log.stdout.txt"
    $exitCode = $LASTEXITCODE
    Write-Output "EngineeringMaterials UE import exit $exitCode ($log)"
    if ($exitCode -ne 0) {
        Select-String -LiteralPath $log -Pattern 'LogPython: Error|Error:|EngineeringMaterials saved' |
            Select-Object -Last 25 | ForEach-Object Line
        throw "UE asset import exited with $exitCode"
    }
    Select-String -LiteralPath $log -SimpleMatch 'EngineeringMaterials saved ','EngineeringMaterials import completed' | ForEach-Object Line
} finally {
    $env:ENGINEERING_SOURCE = $oldSource
    $env:ENGINEERING_BATCH = $oldBatch
    if ($held) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
