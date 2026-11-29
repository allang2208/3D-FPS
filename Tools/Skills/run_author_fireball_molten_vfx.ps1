param(
    [string]$ProjectRoot = 'D:/FPS3D/FPSGAME',
    [string]$UeCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$ReceiptPath = 'F:/FPSGAMEData/ArtProduction/FireballSpec20261128/R1/molten-vfx-receipt.json'
)

$ErrorActionPreference = 'Stop'
$receiptDir = Split-Path -Parent $ReceiptPath
if ($receiptDir) { New-Item -ItemType Directory -Path $receiptDir -Force | Out-Null }
$logPath = Join-Path $receiptDir ('ue-fireball-molten-vfx-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process | Where-Object {
            $_.Name -in @('cl.exe', 'link.exe', 'UnrealBuildTool.exe') -or
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or
            ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'D:[\/]FPS3D[\/]FPSGAME')
        })
        if (-not $busy.Count) { break }
        try { Wait-Process -Id $busy[0].ProcessId -Timeout 45 -ErrorAction Stop } catch {}
    }

    $scriptPath = "$ProjectRoot/Tools/Skills/author_fireball_molten_vfx.py"
    $ueArgs = @(
        "$ProjectRoot/FPSGAME.uproject",
        '-unattended', '-nop4', '-nosplash', '-nosound', '-nullrhi',
        "-abslog=$logPath",
        '-run=pythonscript',
        "-script=$scriptPath"
    )
    & $UeCmd @ueArgs *> ($logPath + '.stdout.txt')
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0 -or -not (Test-Path -LiteralPath $ReceiptPath)) {
        Get-Content -LiteralPath ($logPath + '.stdout.txt') -Tail 40 -ErrorAction SilentlyContinue
        throw "Headless UE5 Fireball Molten Core VFX authoring failed (exit=$exitCode). Log: $logPath"
    }
    Write-Host "UE5 Fireball Molten Core VFX authoring completed. Receipt: $ReceiptPath"
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
