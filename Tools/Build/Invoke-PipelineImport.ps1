# Preserve both original pipeline argument contracts, environment keys, logs and receipts.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('audio','motion')][string]$Pipeline,
    [Parameter(Mandatory)][string]$SpecPath,
    [Parameter(Mandatory)][string]$ReceiptPath,
    [Parameter(Mandatory)][string]$ProjectRoot,
    [Parameter(Mandatory)][string]$UeCmd
)
$ErrorActionPreference='Stop'
. "$PSScriptRoot/BuildWindow.ps1"
$resolvedSpec=(Get-Item -LiteralPath $SpecPath).FullName
$receiptFile=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReceiptPath)
$receiptDir=Split-Path -Parent $receiptFile
[void][IO.Directory]::CreateDirectory($receiptDir)
$uproject=(Get-Item -LiteralPath (Join-Path $ProjectRoot 'FPSGAME.uproject')).FullName
$tool=(Get-Item -LiteralPath $UeCmd).FullName
$scriptPath=(Get-Item -LiteralPath (Join-Path $ProjectRoot "Tools/$($Pipeline)Pipeline/import_$($Pipeline)_ue.py")).FullName
$specKey='FPSGAME_'+$Pipeline.ToUpperInvariant()+'_IMPORT_SPEC'
$receiptKey='FPSGAME_'+$Pipeline.ToUpperInvariant()+'_IMPORT_RECEIPT'
$receipt=Invoke-FpsV3Queue -Kind Commandlet -Label "$Pipeline $resolvedSpec" -Key "pipeline|$Pipeline|$uproject" -MergeSeconds 0 -AssetMutex -RequiredMB 8192 -Work {
    param($jobInfo)
    $logPath=Join-Path $receiptDir "ue-$Pipeline-import-$($jobInfo.Id).log"
    $prevSpec=[Environment]::GetEnvironmentVariable($specKey,'Process')
    $prevReceipt=[Environment]::GetEnvironmentVariable($receiptKey,'Process')
    try {
        [Environment]::SetEnvironmentVariable($specKey,$resolvedSpec,'Process')
        [Environment]::SetEnvironmentVariable($receiptKey,$receiptFile,'Process')
        $start=[DateTime]::UtcNow
        & $tool $uproject -unattended -nop4 -nosplash -nosound -nullrhi "-abslog=$logPath" -run=pythonscript "-script=$scriptPath" *> "$logPath.stdout.txt"
        $code=$LASTEXITCODE
    } finally {
        [Environment]::SetEnvironmentVariable($specKey,$prevSpec,'Process')
        [Environment]::SetEnvironmentVariable($receiptKey,$prevReceipt,'Process')
    }
    $ok=$code -eq 0 -and (Test-Path -LiteralPath $receiptFile) -and ([IO.File]::GetLastWriteTimeUtc($receiptFile) -ge $start)
    if (!$ok) { return [ordered]@{State='ImportFailed';ExitCode=1;NativeExitCode=$code;Log=$logPath;Detail='UE failed or no new receipt was produced.'} }
    return [ordered]@{State='Succeeded';ExitCode=0;Log=$logPath;Receipt=$receiptFile}
}
if ($receipt.ExitCode -ne 0) {
    if ($receipt.Log) {Get-Content -LiteralPath ($receipt.Log+'.stdout.txt') -Tail 25 -ErrorAction SilentlyContinue}
    throw "Headless UE5 $Pipeline import failed. $($receipt.Detail) Log: $($receipt.Log)"
}
Write-Host "UE5 $Pipeline import completed. Receipt: $receiptFile"
