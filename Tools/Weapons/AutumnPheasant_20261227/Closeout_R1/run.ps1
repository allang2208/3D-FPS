param([switch]$ApplyLOD)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/AutumnPheasant_20261227/Closeout_R1'
[void][IO.Directory]::CreateDirectory($work)
$stage=if ($ApplyLOD){'lods'}else{'readback'}
if ($ApplyLOD -and !(Test-Path -LiteralPath "$work/before.json")){
    Copy-Item -LiteralPath "$work/assets.json" -Destination "$work/before.json" -ErrorAction Stop
}
$log=Join-Path $work ($stage+'-'+(Get-Date -Format yyyyMMdd-HHmmss)+'.log')
Write-Output "Log $log"
& "$root/Tools/Build/Invoke-UEPython.ps1" -ScriptPath "$PSScriptRoot/$stage.py" -Options @('-nullrhi',"-abslog=$log") -OutputPath "$log.stdout"
exit $LASTEXITCODE
