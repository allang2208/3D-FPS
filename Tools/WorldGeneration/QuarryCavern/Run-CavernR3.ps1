<#
.SYNOPSIS
Headless UE 5.8 Python runner for Quarry Cavern R3 (Magnet VFX Sinkhole Grotto).
Follows FPSGAME storage rule 4.1 & editor-open-development.md:
  - Acquires Local\CodexUeMcp-Port-8000 mutex
  - Stages isolated host in F:/FPSGAMEData/ArtProduction/QuarryCavern/R3_SinkholeGrotto/
  - Uses explicit shared F:/FPSGAMEData/Caches/DerivedDataCache (+Zen +VT)
  - Runs headless -NullRHI (never opens interactive UE Editor)
#>
param(
    [Parameter(Mandatory=$true)][string]$ScriptPath,
    [Parameter(Mandatory=$true)][string]$Tag,
    [string]$BatchDir = 'F:/FPSGAMEData/ArtProduction/QuarryCavern/R3_SinkholeGrotto'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path "$PSScriptRoot/../../..").Path
$cmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$absScript = (Resolve-Path $ScriptPath).Path
New-Item -ItemType Directory -Force -Path $BatchDir | Out-Null

$run = Join-Path $BatchDir ("Host-$Tag-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$stage = Join-Path $run 'Host'
$binary = Join-Path $stage 'Binaries/Win64'
New-Item -ItemType Directory -Force -Path $binary | Out-Null

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    Copy-Item -LiteralPath "$project/FPSGAME.uproject" -Destination $stage
    Copy-Item -Recurse -LiteralPath "$project/Config" -Destination $stage
    foreach ($name in 'Content','Plugins','Shaders') {
        New-Item -ItemType Junction -Path "$stage/$name" -Target "$project/$name" | Out-Null
    }
    $manifest = Get-Content -Raw -LiteralPath "$project/Binaries/Win64/UnrealEditor.modules" | ConvertFrom-Json
    foreach ($name in @('UnrealEditor.modules') + @($manifest.Modules.PSObject.Properties.Value)) {
        Copy-Item -LiteralPath "$project/Binaries/Win64/$name" -Destination $binary
    }
    $env:UE_SKIP_UBT_SDK_SETUP = '1'
    $logFile = Join-Path $BatchDir ("$Tag-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".log")
    $params = @(
        ('"' + $stage + '/FPSGAME.uproject"'), '/Engine/Maps/Entry', '-run=pythonscript',
        ('-script="' + $absScript + '"'), '-unattended', '-nop4', '-nosplash', '-nosound', '-NullRHI', '-Multiprocess',
        '-AssetGatherAll=false', '-NoAssetRegistryCacheWrite',
        '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
        '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
        '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
        ('-abslog="' + $logFile + '"'),
        '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        '-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False'
    )
    $proc = Start-Process -FilePath $cmd -ArgumentList $params -WindowStyle Hidden -Wait -PassThru
    Write-Host "LOG: $logFile | EXIT=$($proc.ExitCode)"
    Select-String -Path $logFile -Pattern '\[TEX\]|\[MESH\]|\[LOCAL|CAVERN_R3_|Traceback|LogPython: Error|Fatal error|Error:' | Select-Object -Last 60 | ForEach-Object { Write-Host $_.Line }
    if ($proc.ExitCode -ne 0) {
        throw "UE Python step '$Tag' failed (exit=$($proc.ExitCode)). See $logFile"
    }
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
    # Safely clean up staged junction links (rmdir junction only, NEVER recurse into Content!)
    foreach ($name in 'Content','Plugins','Shaders') {
        $j = Join-Path $stage $name
        if (Test-Path $j) { cmd /c "rmdir `"$j`"" | Out-Null }
    }
    if (Test-Path $run) { Remove-Item -Recurse -Force $run -ErrorAction SilentlyContinue }
}
