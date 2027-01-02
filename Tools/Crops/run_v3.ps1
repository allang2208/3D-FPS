# Offline rebuild only. Never recreate the former commandlet host.
param([ValidateSet('rebuild','import','readback')][string]$Phase='rebuild',[switch]$RefreshLODs,
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
      [string]$Python='python')
$ErrorActionPreference='Stop'
if($Phase -ne 'rebuild' -or $RefreshLODs){ throw 'The 2026 host has retired. Specify rebuild to generate local files only.' }
$project=(Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$destination=Join-Path $project ('Work/CropsV3-'+[guid]::NewGuid().ToString('N'))
$producer=Join-Path $project 'SourceAssets/ProductionMasters_20261228/FieldWorks/FW-CROPS-R01/rebuild.py'
& $Python -I -B -X utf8 $producer $destination --blender $Blender
if($LASTEXITCODE -ne 0){throw 'Crop rebuild did not complete'}
Write-Output $destination
