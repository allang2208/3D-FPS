# Retired publisher. Explicit offline recovery only.
param([Parameter(Mandatory=$true)][string]$NewOutput)
$ErrorActionPreference="Stop"
$Project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "../../..")).Path
python -B -X utf8 (Join-Path $Project "SourceAssets/ProductionMasters_20261228/Branches69/BRN-RUNES-R01/rebuild.py") $NewOutput
if ($LASTEXITCODE -ne 0) { throw "Offline recovery stopped." }
