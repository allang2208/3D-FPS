$ErrorActionPreference='Stop'
& py -3.11 -B "$PSScriptRoot/rig_seed.py"
if($LASTEXITCODE){throw 'Failed to stage'}
& pwsh -NoProfile -File "$PSScriptRoot/rig.ps1" -Task rig_build
if($LASTEXITCODE){throw 'LOD creation failed'}
& pwsh -NoProfile -File "$PSScriptRoot/rig.ps1" -Task rig_cold
if($LASTEXITCODE){throw 'Reload failed'}
