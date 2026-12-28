# Foreground, non-interactive asset production. A commandlet has side effects and is never merged or replayed.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string[]]$CommandletArguments,
    [string]$EngineRoot='E:/Program Files (x86)/UE_5.8',
    [ValidateRange(1,1440)][int]$WaitMinutes=120,
    [ValidateRange(4096,131072)][int]$RequiredMB=8192,
    [switch]$AssetMutex,
    [switch]$AllEditors,
    [string]$OutputPath,
    [string]$ProjectFile,
    [switch]$ReadOnlyReview
)
$ErrorActionPreference='Stop'
. "$PSScriptRoot/BuildWindow.ps1"
if (!($CommandletArguments -match '^-run=[A-Za-z0-9_]+$') -or ($CommandletArguments -match '^(-project=|.*\.uproject$)')) {
    throw 'Supply a commandlet using -run=Name. The project is set by the coordinator.'
}
$editorCmd=(Get-Item -LiteralPath (Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe')).FullName
if (!$ProjectFile) {$ProjectFile=Join-Path $fpsV2Root 'FPSGAME.uproject'}
$uproject=(Get-Item -LiteralPath $ProjectFile).FullName
if ([IO.Path]::GetExtension($uproject) -ne '.uproject') {throw 'Expected a .uproject file.'}
$operationKind=if ($ReadOnlyReview) {'Review'} else {'Commandlet'}
$workKey="Commandlet|$editorCmd|$uproject"
$receipt=Invoke-FpsV3Queue -Kind $operationKind -Label "$($CommandletArguments -match '^-run=') $OutputPath" -Key $workKey -MergeSeconds 0 -WaitMinutes $WaitMinutes -RequiredMB $RequiredMB -WaitForEditor -AssetMutex:$AssetMutex -AllEditors:$AllEditors -Work {
    param($jobInfo)
    $log=if ($OutputPath) {$OutputPath} else {Join-Path $fpsV2Logs ("commandlet-"+$jobInfo.Id+".out")}
    $paramsForEditor=@($uproject)+$CommandletArguments+@('-unattended','-nosplash','-nop4')
    & $editorCmd @paramsForEditor *> $log
    $code=$LASTEXITCODE
    $outcome=if ($code -eq 0) {'Succeeded'} else {'CommandletFailed'}
    $detail=if ($code -ne 0) {"Commandlet exited with $code. See $log"} else {''}
    if ($code -and [IO.File]::Exists($log)) {
        try {
            $summary=''
            foreach ($line in (Read-FpsBuildLog -Path $log -Tail)) {
                if ($line -match 'Unhandled Exception:|Assertion failed:|Fatal error: .+|LogPython: Error: (?:RuntimeError|ValueError|OSError|FileNotFoundError|AssertionError)') {
                    $summary=$line;break
                }
                if (!$summary -and $line -match 'Log\w+: Error: (?!\[Callstack\])\S') {$summary=$line}
            }
            if ($summary) {$detail+=" "+$summary.Substring(0,[Math]::Min($summary.Length,400))}
        } catch [IO.IOException] {Write-Verbose 'The commandlet log is unavailable.'}
    }
    return [ordered]@{State=$outcome;ExitCode=$code;Log=$log;Detail=$detail}
}
Write-Host "[commandlet] batch=$($receipt.Batch) result=$($receipt.State) exit=$($receipt.ExitCode) log=$($receipt.Log)"
if ($receipt.ExitCode -ne 0) {throw "Commandlet failed ($($receipt.State), $($receipt.ExitCode)). $($receipt.Detail) See $($receipt.Log)"}
exit 0
