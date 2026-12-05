<#
.SYNOPSIS
Headless UE 5.8 native PCG generation runner using Epic's official PCGWorldPartitionBuilder.
Generates & saves all HISM instances for PCG_MineCavernMaster inside /Game/GameMaps/Design/L_QuarryCavern_Subject
without opening the interactive UE Editor!
#>
param(
    [string]$MapPath = '/Game/GameMaps/Design/L_QuarryCavern_Subject',
    [string]$IncludeGraphNames = 'PCG_MineCavernMaster',
    [string]$BatchDir = 'F:/FPSGAMEData/ArtProduction/QuarryCavern/MinePCG'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path "$PSScriptRoot/../../..").Path
$cmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
New-Item -ItemType Directory -Force -Path $BatchDir | Out-Null

$run = Join-Path $BatchDir ("Host-PCGBuild-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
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
    $logFile = Join-Path $BatchDir ("PCGBuild-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".log")
    $params = @(
        ('"' + $stage + '/FPSGAME.uproject"'),
        $MapPath,
        '-run=WorldPartitionBuilderCommandlet',
        '-Builder=PCGWorldPartitionBuilder',
        ('-IncludeGraphNames=' + $IncludeGraphNames),
        '-GenerateComponentEditingModeNormal',
        '-AllowCommandletRendering',
        '-RenderOffscreen',
        '-d3d12',
        '-unattended', '-nop4', '-nosplash', '-nosound', '-Multiprocess',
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
    Write-Output "PCG_BUILD_LOG: $logFile | EXIT=$($proc.ExitCode)"
    if ($proc.ExitCode -ne 0) {
        Get-Content $logFile -Tail 50 | Write-Output
        throw "UE PCGWorldPartitionBuilder failed (exit=$($proc.ExitCode))"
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
