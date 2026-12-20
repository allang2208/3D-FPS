$ErrorActionPreference='Stop'
& "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" -B "$PSScriptRoot/seed_optic.py"
if($LASTEXITCODE){throw 'Source assembly incomplete'}
& "$PSScriptRoot/optic_stage.ps1" -Task optic
exit $LASTEXITCODE
