$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/AutumnPheasant_20261227/Closeout_R1'
[void][IO.Directory]::CreateDirectory($work)
$log=Join-Path $work ('authority-'+(Get-Date -Format yyyyMMdd-HHmmss)+'.log')
Write-Output "Log $log"
& "$root/Tools/Build/Invoke-UEHeavy.ps1" -AssetMutex -CommandletArguments @('-run=ShotgunAttachmentAudit','-OverUnder725','-nullrhi','-nosound',"-abslog=$log") -OutputPath "$log.stdout"
exit $LASTEXITCODE
