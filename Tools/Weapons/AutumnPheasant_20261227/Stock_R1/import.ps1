$ErrorActionPreference='Stop'
$p=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$w=Join-Path $p 'Work/AutumnPheasant_20261227/Stock_R1'
$log=Join-Path $w ("import-"+(Get-Date -Format yyyyMMdd-HHmmss)+".log")
$opt=@('-nullrhi',"-abslog=$log")
Write-Output "Log $log"
& "$p/Tools/Build/Invoke-UEPython.ps1" -ScriptPath "$PSScriptRoot/import_rears.py" -Options $opt -OutputPath "$log.stdout"
exit $LASTEXITCODE
