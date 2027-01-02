param([ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Receipt='pipeline-before')
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
$folder=Join-Path $project ('Work/PLR-KAIT-R01/Furniture-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $folder | Out-Null
$output=Join-Path $folder ($Receipt+'.json')
Write-Output $output
& (Join-Path $queue 'Invoke-UEHeavy.ps1') -CommandletArguments @('-run=FurnitureBodyDiagnosis',('-Out='+$output),'-nullrhi') -AssetMutex -AllEditors
