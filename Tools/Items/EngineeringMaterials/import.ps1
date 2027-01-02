# Only enqueue a fresh Engineering Materials V2 import. Never hold the asset mutex here.
[CmdletBinding()]
param(
    [string]$ArtRoot = 'F:/FPSGAMEData/ArtProduction',
    [ValidateSet('20261212-V2')][string]$Batch = '20261212-V2'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$root = (Resolve-Path -LiteralPath $ArtRoot).Path
$scriptFile = Join-Path $PSScriptRoot 'import_ue.py'
$queue = Join-Path $project 'Tools/Build/Invoke-UEPython.ps1'
$run = [guid]::NewGuid().ToString('N')
$receipt = Join-Path $root "EngineeringMaterials/$Batch/Imports/$run.json"
$oldRoot = $env:FPS_ENGINEERING_ART_ROOT
$oldRun = $env:FPS_ENGINEERING_IMPORT_RUN
try {
    $env:FPS_ENGINEERING_ART_ROOT = $root
    $env:FPS_ENGINEERING_IMPORT_RUN = $run
    & $queue -ScriptPath $scriptFile -Options @('-NullRHI')
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $receipt -PathType Leaf)) {
        throw "Import incomplete ($run). Inspect the original batch before any further publication."
    }
    $record = Get-Content -LiteralPath $receipt -Encoding UTF8 -Raw | ConvertFrom-Json
    if ($record.run -ne $run -or $record.source.source_design -ne $Batch -or
        $record.saved.Count -ne 5 -or !$record.ticket -or !$record.complete) {
        throw "Invalid Engineering Materials receipt: $receipt"
    }
    Write-Output $receipt
} finally {
    $env:FPS_ENGINEERING_ART_ROOT = $oldRoot
    $env:FPS_ENGINEERING_IMPORT_RUN = $oldRun
}
