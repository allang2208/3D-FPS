$ErrorActionPreference='Stop'

& pwsh -NoProfile -File "$PSScriptRoot/three.ps1" -Task three_build
if($LASTEXITCODE){throw 'LOD creation failed'}
& pwsh -NoProfile -File "$PSScriptRoot/three.ps1" -Task three_cold
if($LASTEXITCODE){throw 'Reload failed'}
