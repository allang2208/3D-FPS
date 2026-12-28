param(
    [string]$Blender = 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
    [string]$Python = "$env:USERPROFILE/AppData/Local/Programs/Python/Python311/python.exe"
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$source = Join-Path $project 'SourceAssets/AfternoonNotebook/20261226-R1'
$kit = Join-Path $project 'Tools/Items/EquipmentBlueprint'
& $Python (Join-Path $kit 'stocks.py') $source --afternoon
if ($LASTEXITCODE) { throw 'Binding material creation failed' }
foreach ($step in 'folio.py','icon.py') {
    & $Blender --background --factory-startup --python-exit-code 1 --python (Join-Path $kit $step) -- $source --afternoon
    if ($LASTEXITCODE) { throw "Book production failed at $step" }
}
Copy-Item -LiteralPath (Join-Path $source 'Icons/afternoon_notebook.png') -Destination (Join-Path $project 'Content/ColdSteelData/Icons/afternoon_notebook.png')
