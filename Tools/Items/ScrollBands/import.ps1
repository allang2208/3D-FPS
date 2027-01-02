# UE starts only inside the V4.2 queue. Do not hold a second mutex.
[CmdletBinding()]
param([ValidateSet('All','Ivory','Green')][string]$Branch='All')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$entry=switch ($Branch) {
    'Ivory' {'Tools/AssetHygiene/SourceConsolidation/WovenCloseout/import_ivory.py'}
    'Green' {'Tools/Items/AlchemyBlueprint/import_alchemy_blueprint_ue.py'}
    'All'   {'Tools/Items/ScrollBands/Woven/import_ue.py'}
}
$queue=Join-Path $project 'Tools/Build/Invoke-UEPython.ps1'
& $queue -ScriptPath (Join-Path $project $entry) -Options @('-NullRHI')
if ($LASTEXITCODE -ne 0) { throw "Inspect the Woven queue ticket. Do not replay a failed save." }
