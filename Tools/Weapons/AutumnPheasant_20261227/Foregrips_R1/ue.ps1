param([ValidateSet('source_pose','publish_assets')][string]$Stage)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/AutumnPheasant_20261227/Foregrips_R1'
[void][IO.Directory]::CreateDirectory($work)
$log=Join-Path $work ($Stage+'-'+(Get-Date -Format yyyyMMdd-HHmmss)+'.log')
Write-Output "Log $log"
& "$root/Tools/Build/Invoke-UEPython.ps1" -ScriptPath "$PSScriptRoot/$Stage.py" -Options @('-nullrhi',"-abslog=$log") -OutputPath "$log.stdout"
exit $LASTEXITCODE
