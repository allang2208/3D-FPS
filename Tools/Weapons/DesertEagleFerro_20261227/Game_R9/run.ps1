param([ValidateSet('assets','authority','wire','all')][string]$Mode='all',[ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run='net1')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$data=if ($env:FPS_ART_DATA) {$env:FPS_ART_DATA} else {'F:/FPSGAMEData'}
$folder=Join-Path $data 'ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R9'
New-Item -ItemType Directory -Force $folder|Out-Null
if($Mode -eq 'assets'){
    $env:FERRO_AUDIT_PHASE=$Run
    & "$project/Tools/Build/Invoke-UEPython.ps1" -ScriptPath "$PSScriptRoot/assets.py" -Options @('-NullRHI','-stdout','-FullStdOutLogOutput',"-abslog=$folder/$Run.log") -OutputPath "$folder/$Run.console"
} else {
    $python=if($env:FERRO_PYTHON){$env:FERRO_PYTHON}else{(Get-Command python.exe -CommandType Application|Select-Object -First 1).Source}
    & "$project/Tools/Build/Invoke-QueuedTask.ps1" -Kind Review -Label "Ferro $Mode $Run" -Program $python -ArgumentList @("$PSScriptRoot/network.py",$Run,$Mode) -RequiredMB 10500 -RequiredCommitMB 15360 -AssetMutex
}
exit $LASTEXITCODE
