param([string]$EngineRoot='E:/Program Files (x86)/UE_5.8',[ValidateSet('FPSGAMEEditor')][string[]]$Targets=@('FPSGAMEEditor'))
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
& (Join-Path $root 'Tools/Build/Build-Editor.ps1') -EngineRoot $EngineRoot
exit $LASTEXITCODE
