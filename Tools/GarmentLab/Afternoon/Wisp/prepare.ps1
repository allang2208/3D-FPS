# Keep R13 immutable. The new run reuses the fitted R13 textile maps and original R6 armature.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition='R14')
$ErrorActionPreference='Stop'
& "$PSScriptRoot/../Sky/prepare.ps1" -Edition $Edition
$env:AF_13="$env:AF_BASE/Heads/R13"
$stock="$env:AF_BASE/Heads/R14"
if(!(Test-Path -LiteralPath "$stock/Author/tailored.npz")){$stock=$env:AF_13}
Copy-Item -LiteralPath "$stock/Author/tailored.npz" -Destination "$env:DN_WORK/Author"
Copy-Item -Path "$stock/Game/*.png" -Destination "$env:DN_WORK/Game" -Force
