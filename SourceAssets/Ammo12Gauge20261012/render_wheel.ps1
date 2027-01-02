param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Name='wheel-before',[switch]$ReopenAfterMissingIcon)
$ErrorActionPreference='Stop'
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$dest = Join-Path $project ('Work/WRT-AMMO-R01/Render-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $dest | Out-Null
$png = Join-Path $dest ($Name + '.png')
$arguments = @('-run=ShotgunAmmoIconDiagnosis','-AllowCommandletRendering','-RenderOffscreen',('-Output=' + $png))
if ($ReopenAfterMissingIcon) { $arguments += '-ReopenAfterMissingIcon' }
Write-Output $png
& (Join-Path $project 'Tools/Build/Invoke-UEHeavy.ps1') -CommandletArguments $arguments -AssetMutex -AllEditors
