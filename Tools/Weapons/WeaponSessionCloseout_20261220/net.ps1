$ErrorActionPreference='Stop'
& "$PSScriptRoot/host.ps1"
& py -3.11 -u -B "$PSScriptRoot/loopback.py"
if($LASTEXITCODE){throw 'See isolated UDP session logs'}
