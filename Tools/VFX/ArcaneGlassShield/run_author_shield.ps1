param(
    [string]$Data = 'F:/FPSGAMEData',
    [string]$Engine = 'E:/Program Files (x86)/UE_5.8/Engine'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$uproject = Join-Path $project 'FPSGAME.uproject'
$batch = "$Data/ArtProduction/VFX/ArcaneGlassShield/V1_20261223"
$env:SHIELD_BATCH = $batch
New-Item -ItemType Directory -Path $batch -Force | Out-Null
$log = Join-Path $batch ("Author-" + (Get-Date -Format 'HHmmss') + ".log")

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    $active = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -match 'FPSGAME' }
    if ($active) { throw 'Active FPSGAME editor detected. Leave its loaded state intact.' }
    while ($true) {
        $busy = Get-CimInstance Win32_Process | Where-Object {
            ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'FPSGAME.uproject') -or
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool')
        }
        if (!$busy) { break }
        Start-Sleep -Seconds 4
    }
    $argsUE = @(
        $uproject, '-NullRHI', '-unattended', '-nop4', '-nosplash', '-nosound',
        '-NoAutoSDK', '-NoLiveCoding', '-NoTurnkey', '-Multiprocess', '-NoZenAutoLaunch',
        '-ddc=InstalledNoZenLocalFallback',
        "-LocalDataCachePath=$Data/Caches/DerivedDataCache",
        "-ZenDataPath=$Data/Caches/DerivedDataCache/Zen",
        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Data/Caches/DerivedDataCache/VT",
        "-abslog=$log", '-run=pythonscript', "-script=$PSScriptRoot/author_arcane_glass_shield_ue5.py"
    )
    Write-Host "Running ArcaneGlassShield UE5 headless author -> $log"
    & "$Engine/Binaries/Win64/UnrealEditor-Cmd.exe" @argsUE *> "$log.stdout.txt"
    $exit = $LASTEXITCODE
    if ($exit -ne 0 -or !(Select-String -LiteralPath $log -SimpleMatch 'ARCANE_SHIELD_AUTHOR_COMPLETE' -Quiet)) {
        Select-String -Path $log -Pattern 'LogPython: Error|LogMaterial: Error|Error:|Fatal error|Assertion failed' | Select-Object -Last 20
        throw "ArcaneGlassShield authoring failed (exit=$exit), see $log"
    }
    Write-Host "SUCCESS: ArcaneGlassShield authored cleanly -> $log"
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
