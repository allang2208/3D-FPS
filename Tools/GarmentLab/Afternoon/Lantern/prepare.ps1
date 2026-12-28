# New production edition. Never change the R6 garments, R11 dragon or R12 sky.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition='R13')
$ErrorActionPreference='Stop'
& "$PSScriptRoot/../Sky/prepare.ps1" -Edition $Edition
$env:AF_REST="$env:AF_BASE/Heads/R12"
New-Item -ItemType Directory -Path "$env:DN_WORK/Maps" |Out-Null
Copy-Item -Path "$env:AF_SIX/Maps/Wool_*.png" -Destination "$env:DN_WORK/Maps"
Copy-Item -LiteralPath "$env:AF_REST/Game/WeatherField.png" -Destination "$env:DN_WORK/Game"
