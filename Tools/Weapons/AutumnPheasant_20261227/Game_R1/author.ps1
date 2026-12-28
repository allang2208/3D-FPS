param([ValidateSet('ue_mesh','ue_anim','ue_assembly')][string]$Stage='ue_mesh')
$ErrorActionPreference='Stop'
$projectRoot=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$workRoot=Join-Path $projectRoot 'Work/AutumnPheasant_20261227/Game_R1'
[void][IO.Directory]::CreateDirectory($workRoot)
$log=Join-Path $workRoot ($Stage+'-'+(Get-Date -Format yyyyMMdd-HHmmss)+"-$PID.log")
$options=@('/Engine/Maps/Entry','-run=pythonscript',"-script=$PSScriptRoot/$Stage.py",'-nullrhi','-nosound','-Multiprocess','-NoAssetRegistryCacheWrite',"-abslog=$log")
& "$projectRoot/Tools/Build/Invoke-UEHeavy.ps1" -AssetMutex -CommandletArguments $options -OutputPath "$log.stdout"
Get-Content -LiteralPath "$log.stdout" -Tail 10
exit $LASTEXITCODE
