# A list describes ordered dependencies. It never grants permission to release
# the work window between steps. Independent jobs use separate ordinary calls.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][hashtable[]]$Stages,
    [string[]]$Inputs=@(),
    [hashtable]$Limits=@{},
    [switch]$PlanOnly
)
$ErrorActionPreference='Stop'
. "$PSScriptRoot/BuildWindow.ps1"
. "$PSScriptRoot/TaskPlan.ps1"
$planStream34=$PSCmdlet
$taskPlan34=New-FpsTaskPlan $Stages $Inputs $Limits
if ($PlanOnly) {
    # Return review data, not a resumable token. A real submission re-reads
    # its source and builds a fresh plan in the caller.
    return [pscustomobject]@{
        State='PlanOnly';WindowPolicy='Together';TicketCreated=$false
        Kind=$taskPlan34.Kind;AssetMutex=$taskPlan34.AssetMutex
        RequiredMB=$taskPlan34.RequiredMB;RequiredCommitMB=[Math]::Max($taskPlan34.RequiredMB,$taskPlan34.RequiredCommitMB)
        MaxActions=$taskPlan34.MaxActions;WaitMinutes=$taskPlan34.WaitMinutes
        Inputs=@($taskPlan34.Pins.Keys | Sort-Object)
        Steps=@(foreach ($item34 in $taskPlan34.Items) {
            [pscustomobject]@{Step=$item34.Index;Label=$item34.Label;Script=$item34.Script
                Kind=$item34.Kind;Publishes=$item34.Publishes;NewDirectory=$item34.NewDirectory
                Creates=$item34.Creates;Protect=$item34.Protect;ExitFile=$item34.ExitFile}
        })
    }
}
$outer34=Get-FpsV3Parent
if ($outer34 -and $outer34.Revision -in '3.4','3.5' -and (
    $outer34.RequiredMB -lt $taskPlan34.RequiredMB -or $outer34.RequiredCommitMB -lt $taskPlan34.RequiredCommitMB)) {
    throw 'The enclosing window does not meet the requirements of this complete plan.'
}
$groupId34=[guid]::NewGuid().ToString('N')
$heading34="[$($taskPlan34.Items.Count) steps] "+($taskPlan34.Items.Label -join ' > ')
$permit34=@{
    Series=$groupId34;Stage='Together';Kind=$taskPlan34.Kind;Label=$heading34;Key="Plan|$groupId34"
    RequiredMB=$taskPlan34.RequiredMB;RequiredCommitMB=$taskPlan34.RequiredCommitMB
    WaitMinutes=$taskPlan34.WaitMinutes;MaxActions=$taskPlan34.MaxActions;MergeSeconds=0
    AssetMutex=$taskPlan34.AssetMutex;AllEditors=$true;WaitForEditor=$true
}
$receipt34=Invoke-FpsV3Queue @permit34 -Work {
    param($lease34)
    $history34=[Collections.Generic.List[object]]::new()
    $checked34=$taskPlan34.Pins.Clone()
    $phase34=0
    $runningLabel34='preflight'
    $exit34=1
    $publishing34=$false
    try {
        # Check every precondition again after waiting, before any script runs.
        Assert-FpsPlanDestinations $taskPlan34.Fresh
        foreach ($unit34 in $taskPlan34.Items) {
            $phase34=$unit34.Index
            $runningLabel34=$unit34.Label
            $watch34=[Diagnostics.Stopwatch]::StartNew()
            $stepRecord34=[ordered]@{Index=$phase34;Label=$runningLabel34;Kind=$unit34.Kind
                StartedUtc=[datetime]::UtcNow.ToString('o');State='Checking';Publishes=$unit34.Publishes}
            $history34.Add($stepRecord34)
            Assert-FpsPlanPins $checked34
            if ($unit34.NewDirectory -and (Test-Path -LiteralPath $unit34.NewDirectory)) {
                throw "Run directory already exists: $($unit34.NewDirectory)"
            }
            foreach ($newFile34 in $unit34.Creates) {
                if (Test-Path -LiteralPath $newFile34) {throw "Output appeared before its producer: $newFile34"}
            }
            $script34=$unit34.Script
            $arguments34=$unit34.Arguments
            Write-Host "[queue-v3.5] $($lease34.Id) step $phase34/$($taskPlan34.Items.Count) $runningLabel34"
            $stepRecord34.State='Running'
            $publishing34=$unit34.Publishes
            $checkpoint34=@{Ready=$false}
            if ($publishing34) {
                $arguments34['BeforePublish']={
                    param([string]$ReloadExit)
                    if ($checkpoint34.Ready) {throw 'Publication guard was already consumed.'}
                    $requiredExit34=Join-Path $unit34.NewDirectory 'exit.txt'
                    if ([IO.Path]::GetFullPath($ReloadExit) -ne [IO.Path]::GetFullPath($requiredExit34) -or
                        [IO.File]::ReadAllText($requiredExit34).Trim() -cne '0') {throw 'No successful fresh reload.'}
                    Assert-FpsPlanPins $checked34
                    $checkpoint34.Ready=$true
                }
            }
            $global:LASTEXITCODE=0
            & $script34 @arguments34 | ForEach-Object {$planStream34.WriteObject($_)}
            $scriptOK34=$?
            if ($LASTEXITCODE -ne 0) {$exit34=$LASTEXITCODE;throw "Script exit $exit34"}
            if (!$scriptOK34) {throw 'Script returned failure.'}
            # An irreversible final publisher performs its own pre-commit checks.
            # Do not report an unrelated changed input afterwards as a safe retry.
            if ($publishing34 -and !$checkpoint34.Ready) {throw 'Publisher returned without a handoff check.'}
            if (!$publishing34) {
                Assert-FpsPlanPins $checked34
                foreach ($file34 in $unit34.Creates) {
                    $newInfo34=[IO.FileInfo]::new($file34)
                    if (!$newInfo34.Exists -or !$newInfo34.Length -or ($newInfo34.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                        throw "Missing, empty or linked handoff: $file34"
                    }
                }
                if ($unit34.ExitFile -and [IO.File]::ReadAllText($unit34.ExitFile).Trim() -cne '0') {
                    throw "Worker reported failure: $($unit34.ExitFile)"
                }
                foreach ($file34 in @($unit34.Creates)+@($unit34.Protect)) {
                    if (!$checked34.ContainsKey($file34)) {$checked34[$file34]=Get-FpsPlanHash $file34}
                }
            }
            $stepRecord34.State='Succeeded'
            $stepRecord34['Seconds']=[Math]::Round($watch34.Elapsed.TotalSeconds,3)
            $stepRecord34['PinnedFiles']=$checked34.Count
        }
        return [ordered]@{State='Succeeded';ExitCode=0;Detail='';WindowPolicy='Together';Steps=$history34.ToArray()}
    } catch {
        if ($history34.Count) {
            $stepRecord34.State='Stopped'
            $stepRecord34['Seconds']=[Math]::Round($watch34.Elapsed.TotalSeconds,3)
        }
        $detail34="Stopped at step $phase34 ($runningLabel34). "+$_.Exception.Message
        if ($publishing34) {$detail34+=' Publication may have started. Inspect the publisher receipt before any manual retry.'}
        return [ordered]@{State='TaskFailed';ExitCode=$exit34;Detail=$detail34;WindowPolicy='Together'
            FailedStep=$phase34;PublicationMayHaveStarted=$publishing34;Steps=$history34.ToArray()}
    }
}
if ($receipt34.ExitCode -ne 0 -or $receipt34.State -ne 'Succeeded') {
    throw "Plan $groupId34 stopped. $($receipt34.State) $($receipt34.Detail)"
}
