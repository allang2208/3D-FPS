param(
    [ValidateSet('Import','Build','All')][string]$Stage='All',
    [string]$Data='F:/FPSGAMEData',
    [string]$Engine='E:/Program Files (x86)/UE_5.8/Engine'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$uproject = Join-Path $project 'FPSGAME.uproject'
$env:BRIAR_R6_SRC = "$Data/ArtProduction/SourceAssets/Monsters/BriarHood/R6"
$env:BRIAR_R6_BATCH = "$Data/ArtProduction/BriarHood/20261222-R6"
New-Item -ItemType Directory -Path $env:BRIAR_R6_BATCH -Force | Out-Null

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    $active = Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -match 'FPSGAME' }
    if ($active) { throw 'Active FPSGAME UnrealEditor.exe detected. Close Editor first before importing R6 animations / building.' }
    while ($true) {
        $busy = Get-CimInstance Win32_Process | Where-Object {
            ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'FPSGAME.uproject') -or
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool')
        }
        if (!$busy) { break }
        Start-Sleep -Seconds 4
    }

    if ($Stage -in @('Import', 'All')) {
        $log = Join-Path $env:BRIAR_R6_BATCH ("ImportR6-" + (Get-Date -Format 'HHmmss') + ".log")
        $argsUE = @(
            $uproject, '-NullRHI', '-unattended', '-nop4', '-nosplash', '-nosound',
            '-NoAutoSDK', '-NoLiveCoding', '-NoTurnkey', '-Multiprocess', '-NoZenAutoLaunch',
            '-ddc=InstalledNoZenLocalFallback',
            "-LocalDataCachePath=$Data/Caches/DerivedDataCache",
            "-ZenDataPath=$Data/Caches/DerivedDataCache/Zen",
            "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Data/Caches/DerivedDataCache/VT",
            "-abslog=$log", '-run=pythonscript', "-script=$PSScriptRoot/import_r6_attacks.py"
        )
        Write-Host "Importing BriarHood R6 AttackClip & AttackFlurry -> $log"
        & "$Engine/Binaries/Win64/UnrealEditor-Cmd.exe" @argsUE *> "$log.stdout.txt"
        if ($LASTEXITCODE -ne 0) {
            Get-Content -LiteralPath "$log.stdout.txt" -Tail 40
            throw "BriarHood R6 Import failed ($LASTEXITCODE)"
        }
    }

    if ($Stage -in @('Build', 'All')) {
        $log = Join-Path $env:BRIAR_R6_BATCH ("BuildR6-" + (Get-Date -Format 'HHmmss') + ".log")
        Write-Host "Building FPSGAMEEditor -> $log"
        & "$Engine/Build/BatchFiles/Build.bat" FPSGAMEEditor Win64 Development "-Project=$uproject" -NoHotReload -NoHotReloadFromIDE -MaxParallelActions=5 "-Log=$log"
        if ($LASTEXITCODE -ne 0) { throw "BriarHood R6 Build failed ($LASTEXITCODE)" }
    }
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
