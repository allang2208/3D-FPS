param([string]$EngineRoot='E:/Program Files (x86)/UE_5.8',[ValidateSet('install_fab_ue.py','install_textures_ue.py')][string]$Script='install_fab_ue.py',[switch]$Publish)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
if (-not $Publish) { throw 'Publication requires explicit -Publish. For offline recovery use SourceAssets/ProductionMasters_20261228/Branches69/BRN-DRAGON-R01/rebuild.py.' }
$before = $env:FPSGAME_AUTHOR_EDITION
try {
    $env:FPSGAME_AUTHOR_EDITION = 'BRN-DRAGON-R01'
    & (Join-Path $root 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot $Script) -EngineRoot $EngineRoot -Options @('-AllowCommandletRendering','-d3d12','-RenderOffscreen')
    if ($LASTEXITCODE -ne 0) { throw 'Queued authoring failed. Inspect its receipt before continuing.' }
} finally {
    $env:FPSGAME_AUTHOR_EDITION = $before
}
