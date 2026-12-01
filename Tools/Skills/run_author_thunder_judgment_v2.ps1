param(
    [string]$ProjectRoot = 'D:/FPS3D/FPSGAME',
    [string]$UeCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$ReceiptPath = 'F:/FPSGAMEData/ArtProduction/ThunderJudgmentV2_20261129/R2/vfx_assets_receipt.json'
)

$ErrorActionPreference = 'Stop'
$ue = Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'"
if ($ue) { Write-Error "UnrealEditor.exe is running (PID=$($ue.ProcessId)); close UE before authoring."; exit 2 }

$receiptDir = Split-Path -Parent $ReceiptPath
if ($receiptDir) { New-Item -ItemType Directory -Path $receiptDir -Force | Out-Null }
$logPath = Join-Path $receiptDir ('ue-thunder-judgment-r2-sm6-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')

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

    if (Test-Path -LiteralPath $ReceiptPath) { Remove-Item -LiteralPath $ReceiptPath -Force }
    $scriptPath = "$ProjectRoot/Tools/Skills/author_thunder_judgment_v2_assets.py"
    # REAL D3D12 + SM6 offscreen shader verification (catches any HLSL SM6 error immediately, unlike -nullrhi!)
    $ueArgs = @(
        "$ProjectRoot/FPSGAME.uproject",
        '-unattended', '-nop4', '-nosplash', '-nosound', '-NoLiveCoding',
        '-d3d12', '-sm6', '-RenderOffscreen', '-AllowCommandletRendering',
        "-abslog=$logPath",
        '-run=pythonscript',
        "-script=$scriptPath"
    )
    & $UeCmd @ueArgs *> ($logPath + '.stdout.txt')
    $exitCode = $LASTEXITCODE
    $shaderFails = @(Select-String -Path $logPath -Pattern 'Failed to compile Material /Game/Skills/ThunderJudgment/|vector swizzle' -ErrorAction SilentlyContinue)
    if ($exitCode -ne 0 -or -not (Test-Path -LiteralPath $ReceiptPath) -or $shaderFails.Count -gt 0) {
        if ($shaderFails.Count -gt 0) {
            Write-Host "SM6 SHADER COMPILE ERRORS DETECTED:"
            $shaderFails | ForEach-Object { Write-Host $_.Line }
        }
        Get-Content -LiteralPath ($logPath + '.stdout.txt') -Tail 40 -ErrorAction SilentlyContinue
        throw "Headless UE5 Thunder Judgment R2 D3D12/SM6 authoring failed (exit=$exitCode, shaderFails=$($shaderFails.Count)). Log: $logPath"
    }
    Write-Host "UE5 Thunder Judgment R2 D3D12/SM6 authoring PASSED (0 shader failures). Receipt: $ReceiptPath"
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
