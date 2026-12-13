param(
    [string]$ProjectRoot = 'D:/FPS3D/FPSGAME',
    [string]$UeCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$ReceiptPath = 'F:/FPSGAMEData/ArtProduction/MimicCaller/V1_20261211/ue5_mimic_caller_import_receipt.json'
)
# Headless UE 5.8 import for mimicCaller grottoes, serialized with the shared UE batch mutex (same gate as Tools/AudioPipeline/run_ue_import.ps1).
$ErrorActionPreference = 'Stop'
$logDir = 'D:/FPS3D/FPSGAME/Work/MimicCaller'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
New-Item -ItemType Directory -Path (Split-Path -Parent $ReceiptPath) -Force | Out-Null
$logPath = Join-Path $logDir ('ue-mimic-import-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
if (Test-Path -LiteralPath $ReceiptPath) { Remove-Item -LiteralPath $ReceiptPath -Force }

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process | Where-Object {
            $_.Name -in @('cl.exe', 'link.exe', 'UnrealBuildTool.exe') -or
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or
            ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'D:[\\/]FPS3D[\\/]FPSGAME')
        })
        if (-not $busy.Count) { break }
        try { Wait-Process -Id $busy[0].ProcessId -Timeout 45 -ErrorAction Stop } catch [System.TimeoutException] { } catch {
            if (Get-Process -Id $busy[0].ProcessId -ErrorAction SilentlyContinue) { throw }
        }
    }
    $prev = $env:MIMIC_IMPORT_RECEIPT
    $env:MIMIC_IMPORT_RECEIPT = $ReceiptPath
    try {
        $scriptPath = "$ProjectRoot/Tools/WorldGeneration/QuarryCavern/MimicCaller/import_mimic_caller_grotto_ue5.py"
        $ueArgs = @("$ProjectRoot/FPSGAME.uproject", '-unattended', '-nop4', '-nosplash', '-nosound', '-nullrhi',
                    "-abslog=$logPath", '-run=pythonscript', "-script=$scriptPath")
        & $UeCmd @ueArgs *> ($logPath + '.stdout.txt')
        $exitCode = $LASTEXITCODE
    } finally { $env:MIMIC_IMPORT_RECEIPT = $prev }
    Write-Host "UE exit code: $exitCode  log: $logPath"
    if ($exitCode -ne 0 -or -not (Test-Path -LiteralPath $ReceiptPath)) {
        Get-Content -LiteralPath ($logPath + '.stdout.txt') -Tail 30 -ErrorAction SilentlyContinue
        throw "Headless UE5 mimicCaller import failed (exit=$exitCode). Log: $logPath"
    }
    Write-Host "UE5 mimicCaller import completed. Receipt: $ReceiptPath"
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
