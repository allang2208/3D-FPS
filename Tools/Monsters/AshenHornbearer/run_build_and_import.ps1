param(
    [switch]$SkipBuild,
    [switch]$SkipImport,
    [string]$ProjectRoot = 'D:/FPS3D/FPSGAME',
    [string]$BuildBat = 'E:/Program Files (x86)/UE_5.8/Engine/Build/BatchFiles/Build.bat',
    [string]$UeCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
)

$ErrorActionPreference = 'Stop'

$prodDir = 'F:/FPSGAMEData/ArtProduction/AshenHornbearer/R1'
New-Item -ItemType Directory -Path $prodDir -Force | Out-Null
$buildLogDir = Join-Path $ProjectRoot 'Saved/BuildEditor'
New-Item -ItemType Directory -Path $buildLogDir -Force | Out-Null

function Wait-ForFreeHostSlots {
    param([switch]$IncludeUeCmd)
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process | Where-Object {
            $_.Name -in @('cl.exe', 'link.exe', 'UnrealBuildTool.exe') -or
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or
            ($IncludeUeCmd -and $_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'D:[/\\]FPS3D[/\\]FPSGAME[/\\]FPSGAME\.uproject')
        })
        if (-not $busy.Count) { break }
        Write-Host ("[WAIT] Host busy ({0} PID={1}); waiting cleanly..." -f $busy[0].Name, $busy[0].ProcessId)
        try {
            Wait-Process -Id $busy[0].ProcessId -Timeout 30 -ErrorAction Stop
        } catch [System.TimeoutException] {
        } catch {
            if (Get-Process -Id $busy[0].ProcessId -ErrorAction SilentlyContinue) { throw }
        }
    }
}

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try {
        $held = $gate.WaitOne()
    } catch [Threading.AbandonedMutexException] {
        $held = $true
    }

    if (-not $SkipBuild) {
        Wait-ForFreeHostSlots -IncludeUeCmd
        $buildLog = Join-Path $buildLogDir ('ashen-hornbearer-build-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
        Write-Host "[BUILD] Compiling FPSGAMEEditor Win64 Development -> $buildLog"
        & $BuildBat FPSGAMEEditor Win64 Development "-Project=$ProjectRoot/FPSGAME.uproject" -NoHotReload -NoHotReloadFromIDE -MaxParallelActions=5 "-Log=$buildLog"
        $buildExit = $LASTEXITCODE
        Write-Host "[BUILD] BUILD_EXIT=$buildExit"
        if ($buildExit -ne 0) {
            throw "FPSGAMEEditor build failed with exit=$buildExit (log: $buildLog)"
        }
    }

    if (-not $SkipImport) {
        Wait-ForFreeHostSlots -IncludeUeCmd
        $importLog = Join-Path $prodDir ('ue5-import-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
        $scriptPath = Join-Path $ProjectRoot 'Tools/Monsters/AshenHornbearer/step3_import_ashen_hornbearer_ue5.py'
        Write-Host "[IMPORT] Running UE 5.8 -NullRHI headless import -> $importLog"
        $ueArgs = @(
            "$ProjectRoot/FPSGAME.uproject",
            '-NullRHI',
            '-unattended',
            '-nop4',
            '-nosplash',
            '-nosound',
            '-NoAutoSDK',
            '-NoLiveCoding',
            '-NoTurnkey',
            '-Multiprocess',
            '-NoZenAutoLaunch',
            '-ddc=InstalledNoZenLocalFallback',
            '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
            '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
            '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
            "-abslog=$importLog",
            '-run=pythonscript',
            "-script=$scriptPath"
        )
        & $UeCmd @ueArgs *> ($importLog + '.stdout.txt')
        $impExit = $LASTEXITCODE
        Write-Host "[IMPORT] UE_IMPORT_EXIT=$impExit"
        $receiptPath = Join-Path $prodDir 'ue5_import_receipt.json'
        if ($impExit -ne 0 -or -not (Test-Path -LiteralPath $receiptPath)) {
            Get-Content -LiteralPath ($importLog + '.stdout.txt') -Tail 40 -ErrorAction SilentlyContinue
            throw "Headless UE5 import failed (exit=$impExit). Log: $importLog"
        }
        Write-Host "[IMPORT] Receipt verified: $receiptPath"
    }
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
