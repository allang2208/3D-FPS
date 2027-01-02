# Explicit Editor builds only. The one-off dual-target publisher is retired.
param([string[]]$Targets)
$ErrorActionPreference = 'Stop'
if ($args.Count -or $Targets.Count -ne 1 -or $Targets[0] -cne 'FPSGAMEEditor') {
    throw 'Specify -Targets FPSGAMEEditor for an authorized Editor build. No Game build or launch.'
}
& (Join-Path $PSScriptRoot '../../../Tools/Build/Build-Editor.ps1')
