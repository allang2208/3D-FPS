$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
& (Join-Path $project 'Tools/Build/Build-Editor.ps1') -WaitForEditor -AllEditors
