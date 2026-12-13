param(
    [string]$ProjectRoot = 'D:/FPS3D/FPSGAME',
    [string]$UeCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
)
# Headless UE 5.8 import of the mimicCaller disguise kit. Same batch mutex + build/editor wait as
# Tools/MotionPipeline/run_ue_import.ps1 (Local\CodexUeMcp-Port-8000); never kills another editor.
$ErrorActionPreference = 'Stop'
$logDir = "$ProjectRoot/Work/MimicCaller"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$logPath = Join-Path $logDir ('ue-disguise-import-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
$receipt = 'F:/FPSGAMEData/ArtProduction/MimicCaller/V1_20261211/ue5_mimic_disguise_import_receipt.json'
if (Test-Path -LiteralPath $receipt) { Remove-Item -LiteralPath $receipt -Force }

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process | Where-Object {
            $_.Name -in @('cl.exe', 'link.exe', 'UnrealBuildTool.exe') -or
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or
            ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'FPSGAME\.uproject')
        })
        if (-not $busy.Count) { break }
        try { Wait-Process -Id $busy[0].ProcessId -Timeout 45 -ErrorAction Stop } catch [System.TimeoutException] { } catch {
            if (Get-Process -Id $busy[0].ProcessId -ErrorAction SilentlyContinue) { throw }
        }
    }
    $ueArgs = @("$ProjectRoot/FPSGAME.uproject", '-unattended', '-nop4', '-nosplash', '-nosound', '-nullrhi', '-NoLiveCoding',
                "-abslog=$logPath", '-run=pythonscript', "-script=$ProjectRoot/Tools/Monsters/MimicSprite/disguise_import_ue5.py")
    & $UeCmd @ueArgs *> ($logPath + '.stdout.txt')
    $exitCode = $LASTEXITCODE
    Write-Host "UE exit=$exitCode log=$logPath"
    if ($exitCode -ne 0 -or -not (Test-Path -LiteralPath $receipt)) {
        Get-Content -LiteralPath $logPath -ErrorAction SilentlyContinue | Select-String -Pattern 'Error|Traceback|RuntimeError' | Select-Object -Last 25
        throw "Headless UE disguise import failed (exit=$exitCode). Log: $logPath"
    }
    Write-Host "OK receipt: $receipt"
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
