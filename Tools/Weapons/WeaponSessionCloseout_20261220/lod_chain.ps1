$ErrorActionPreference='Stop'
& py -3.11 -B "$PSScriptRoot/seed.py"
if($LASTEXITCODE){throw 'Failed to stage'}
& pwsh -NoProfile -File "$PSScriptRoot/stage.ps1" -Task lod_build
if($LASTEXITCODE){throw 'LOD creation failed'}
& pwsh -NoProfile -File "$PSScriptRoot/stage.ps1" -Task lod_cold
if($LASTEXITCODE){throw 'Reload failed'}
