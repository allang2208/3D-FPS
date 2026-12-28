$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$work=Join-Path $project 'Work/AutumnPheasant_20261227/Short_R1'
$log=Join-Path $work ("import-"+(Get-Date -Format yyyyMMdd-HHmmss)+".log")
$paramsUE=@('/Engine/Maps/Entry','-run=pythonscript',"-script=$PSScriptRoot/import_short.py",'-nullrhi','-nosound','-Multiprocess','-NoAssetRegistryCacheWrite',"-abslog=$log")
Write-Output "Log $log"
& "$project/Tools/Build/Invoke-UEHeavy.ps1" -AssetMutex -CommandletArguments $paramsUE -OutputPath "$log.stdout"
exit $LASTEXITCODE
