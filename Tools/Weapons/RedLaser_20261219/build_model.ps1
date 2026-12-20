# Rebuild into a new sibling of Concept_R1. Does not render, import to UE, or change Content.
param(
    [ValidateSet("R2","R3")][string]$Revision = "R3",
    [string]$Batch = ("Model_" + (Get-Date -Format "yyyyMMdd-HHmmss")),
    [string]$ArtRoot = "F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RedLaser_20261219",
    [string]$Cache = "F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219",
    [string]$Blender = "E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
)
$ErrorActionPreference = "Stop"
if ($Batch -notmatch '^Model_[A-Za-z0-9_-]+$') {throw "Use a new Model_ batch name"}
$Project = (Resolve-Path (Join-Path $PSScriptRoot "../../..")).Path
$Destination = Join-Path $ArtRoot $Batch
$Work = Join-Path $Project "Work\RedLaser_20261219\$Batch"
if (Test-Path -LiteralPath $Destination) {throw "Existing batch preserved at $Destination"}
New-Item -ItemType Directory -Path $Destination,$Work -Force | Out-Null
$previous = @($env:PYTHONPATH,$env:PYTHONUTF8,$env:PYTHONDONTWRITEBYTECODE,$env:NUMBA_CACHE_DIR,$env:RL01_BUILD)
try {
    $env:RL01_BUILD=$Revision
    foreach ($step in @("collect_seats","model","atlas","tangents","transfer","finish","fittings","deliver")) {
        $program = Join-Path $PSScriptRoot "$step.py"
        $log = Join-Path $Work "$step.log"
        Write-Host "RL-01  $step"
        if ($step -in @("collect_seats","model","tangents","deliver")) {
            $env:PYTHONPATH=$previous[0]
            & $Blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python $program -- $Destination $Work *> $log
        } else {
            $env:PYTHONPATH=Join-Path $Cache "py"
            $env:PYTHONUTF8="1"
            $env:PYTHONDONTWRITEBYTECODE="1"
            $env:NUMBA_CACHE_DIR=Join-Path $Cache "nb"
            python -u $program $Destination $Work *> $log
        }
        if ($LASTEXITCODE -ne 0) {throw "$step interrupted. See $log"}
    }
} finally {
    $env:PYTHONPATH=$previous[0]
    $env:PYTHONUTF8=$previous[1]
    $env:PYTHONDONTWRITEBYTECODE=$previous[2]
    $env:NUMBA_CACHE_DIR=$previous[3]
    $env:RL01_BUILD=$previous[4]
}
Write-Host $Destination
