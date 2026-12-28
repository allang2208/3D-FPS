# Historical HUD entry. A Game binary requires an explicit opt-in.
param([switch]$IncludeGame,[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
. "$PSScriptRoot/BuildWindow.ps1"
$outputDirectory=Join-Path $fpsV2Root 'Saved/BuildSurvival20261003'
[void][IO.Directory]::CreateDirectory($outputDirectory)
& "$PSScriptRoot/Build-Editor.ps1" -EngineRoot $EngineRoot -AllEditors -WaitForEditor -WaitMinutes 60 -ReceiptPath "$outputDirectory/Editor-$PID.json"
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
if (!$IncludeGame) {exit 0}
$buildBatch=Join-Path $EngineRoot 'Engine/Build/BatchFiles/Build.bat'
$gameResult=Invoke-FpsV3Queue -Kind Package -Label Game -Key "Game|$fpsV2Root|Development" -WaitMinutes 60 -MergeSeconds 0 -WaitForEditor -AllEditors -Work {
    param($jobInfo)
    $logFile=Join-Path $outputDirectory ("FPSGAME-"+$jobInfo.Id+".log")
    & $buildBatch FPSGAME Win64 Development "-Project=$fpsV2Root/FPSGAME.uproject" -WaitMutex -NoHotReload -NoHotReloadFromIDE "-MaxParallelActions=$($jobInfo.Workers)" "-Log=$logFile" | ForEach-Object {Write-Host $_}
    $code=$LASTEXITCODE
    $state=if (!$code) {'Succeeded'} else {'BuildFailed'}
    return [ordered]@{State=$state;ExitCode=$code;Log=$logFile}
}
if ($gameResult.ExitCode -ne 0) {throw "Game target failed: $($gameResult.Detail) $($gameResult.Log)"}
