<#
.SYNOPSIS
Read-only headless D3D12 offscreen visual QA runner for Quarry Cavern R8 Dungeon Entry Camp.
Uses UnrealEditor-Cmd.exe -RenderOffscreen -AllowCommandletRendering -d3d12 (never opens interactive UE Editor).
Also computes ue5-lighting-workflow luminance gate metrics (Luma>240, Luma>250) for every captured PNG!
#>
param(
    [string]$PassName = 'Pass1',
    [string]$BatchDir = 'F:/FPSGAMEData/ArtProduction/QuarryCavern/R8_CampGrotto',
    [string]$ScriptName = 'capture_cavern_r8_review.py'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path "$PSScriptRoot/../../..").Path
$cmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$absScript = (Resolve-Path "$PSScriptRoot/$ScriptName").Path
$outDir = "F:/FPSGAMEData/ArtReviews/QuarryCavernR8/$PassName"
New-Item -ItemType Directory -Force -Path $BatchDir | Out-Null
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$run = Join-Path $BatchDir ("Host-Review-$PassName-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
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
    $env:FPS_CAVERN_R8_REVIEW_DIR = $outDir
    $env:FPS_CAVERN_R9_SPLIT_REVIEW_DIR = $outDir
    $logFile = Join-Path $BatchDir ("Review-$PassName-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".log")
    $params = @(
        ('"' + $stage + '/FPSGAME.uproject"'), '/Engine/Maps/Entry', '-run=pythonscript',
        ('-script="' + $absScript + '"'), '-unattended', '-nop4', '-nosplash', '-nosound',
        '-RenderOffscreen', '-AllowCommandletRendering', '-d3d12', '-NoTextureStreaming', '-Multiprocess',
        '-AssetGatherAll=false', '-NoAssetRegistryCacheWrite',
        '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
        '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
        '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
        ('-abslog="' + $logFile + '"'),
        '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        '-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False'
    )
    $proc = Start-Process -FilePath $cmd -ArgumentList ($params -join ' ') -WorkingDirectory $stage -WindowStyle Hidden -PassThru
    $proc.WaitForExit()
    Write-Output "REVIEW_LOG: $logFile | EXIT=$($proc.ExitCode) | OUT=$outDir"
    if ($proc.ExitCode -ne 0) {
        Get-Content $logFile -Tail 40 | Write-Output
        throw "UE D3D12 offscreen review failed (exit=$($proc.ExitCode))"
    }
} finally {
    if ($held) { $gate.ReleaseMutex() }
    foreach ($name in 'Content','Plugins','Shaders') {
        $j = Join-Path $stage $name
        if (Test-Path -LiteralPath $j) {
            cmd /c rmdir "$j" 2>$null | Out-Null
        }
    }
    if (Test-Path -LiteralPath $run) {
        Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction SilentlyContinue
    }
}
