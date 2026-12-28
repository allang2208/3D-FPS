$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/AutumnPheasant_20261227/Icons_R2'
$log=Join-Path $work ('import-'+(Get-Date -Format yyyyMMdd-HHmmss)+'.log')
Write-Output "Import log $log"
& "$root/Tools/Build/Invoke-UEPython.ps1" -ScriptPath "$PSScriptRoot/install_ue.py" -Options @('-nullrhi',"-abslog=$log") -OutputPath "$log.stdout"
exit $LASTEXITCODE
