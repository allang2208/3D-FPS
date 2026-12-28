# Read-only. No lease acquisition, scheduling, engine startup or task messaging.
[CmdletBinding()]
param([ValidatePattern('^\d{19}-[a-f0-9]{32}$')][string]$RequestId,[switch]$Json,[switch]$List,
    [ValidateRange(0,200)][int]$Recent=0)
$ErrorActionPreference='Stop'
. "$PSScriptRoot/BuildWindow.ps1"
. "$PSScriptRoot/BuildMetrics.ps1"
function Read-QueueRecord([string]$Part,[string]$Id) {
    if ($Id -notmatch '^\d{19}-[a-f0-9]{32}$') {return}
    $path="$fpsV2Queue/$Part/$Id.json"
    if (![IO.File]::Exists($path)) {return}
    try {return ([IO.File]::ReadAllText($path)|ConvertFrom-Json)}
    catch [IO.FileNotFoundException] {return}
}
# Bounded, read-only receipt view. Count native builds once per batch,
# distinct from followers, completed-result reuse and zero-action native work.
if ($Recent) {
    $items=@(Get-ChildItem -LiteralPath "$fpsV2Queue/Results" -Filter '*.json' -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTimeUtc -Descending | Select-Object -First $Recent)
    $historyRows=@(foreach ($file in $items) {
        $r=Read-QueueRecord Results $file.BaseName
        if (!$r) {continue}
        $type=if ($r.Reused) {$r.ReuseMode}
            elseif ($r.Batch -and $r.Batch -ne $file.BaseName) {'Merged'}
            elseif ($r.State -ne 'Succeeded') {$r.State}
            elseif ($r.LinkedModule) {'Linked'}
            elseif ($r.Kind -eq 'Editor' -and $r.ReportedSuccess -and $r.Total -eq 0) {'UpToDate'}
            else {$r.Kind}
        [pscustomobject]@{
            Id=$file.BaseName;Revision=$r.Revision;Kind=$r.Kind;State=$r.State
            Delivery=$type;Batch=$r.Batch;ReusedFrom=$r.ReusedFrom;Admission=$r.Admission
            WaitSeconds=$r.WaitSeconds;RunSeconds=$r.RunSeconds;BuildSeconds=$r.BuildSeconds
            ActionsPerMinute=$r.ActionsPerMinute;CppPerMinute=$r.CppPerMinute;ResourceLog=$r.ResourceLog
            PreReadSeconds=$r.PreReadSeconds;PreparationSeconds=$r.PreparationSeconds
            ProofSeconds=$r.ProofSeconds;ProofStatus=$r.ProofStatus;Actions=$r.Total
            Series=$r.Series;Stage=$r.Stage;WindowPolicy=$r.WindowPolicy;FailedStep=$r.FailedStep;Steps=$r.Steps;Label=$r.Label;EndedUtc=$r.EndedUtc
            LongSingleTask=($r.Kind -eq 'Commandlet' -and !$r.Stage -and $r.RunSeconds -ge 120)
        }
    })
    if ($Json) {ConvertTo-Json -InputObject $historyRows -Depth 4}
    else {$historyRows | Format-Table Revision,Delivery,WaitSeconds,RunSeconds,ProofStatus,Stage,LongSingleTask,Label -Wrap}
    return
}
$pending=@(
    foreach ($file in Get-ChildItem -LiteralPath "$fpsV2Queue/Pending" -Filter '*.json' -File -ErrorAction SilentlyContinue | Sort-Object Name) {
        $item=Read-QueueRecord Pending $file.BaseName
        if ($item -and [IO.File]::Exists("$fpsV2Queue/Leases/$($item.Id).live") -and ![IO.File]::Exists("$fpsV2Queue/Results/$($item.Id).json")) {$item}
    }
)
$active=Get-FpsV3Running $pending
$remaining=@($pending | Where-Object {!$active -or $active.Requests -notcontains $_.Id})
$turn=Get-FpsV3Turn $remaining
$priority=Get-FpsV32BuildCandidate $remaining
if (!$RequestId) {
    if ($active) {$RequestId=$active.Id}
    elseif ($turn) {$RequestId=$turn.Id}
    else {
        $RequestId=(Get-ChildItem -LiteralPath "$fpsV2Queue/Results" -Filter '*.json' -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1).BaseName
    }
}
$machineError='';$external=@()
try {
    $blockers=@(Get-FpsV2Blocker -AllEditors -AllCompilers | ForEach-Object {"$($_.Name)#$($_.ProcessId)"})
    $memory=Get-FpsV2Resources
    if ($active -or $pending.Count) {$external=@(Get-FpsExternalUE -OwnerId ([int]$active.Owner))}
} catch {$machineError=$_.Exception.Message;$memory=$null;$blockers=@()}
$rank=0
$all=@(
    foreach ($ticket in $pending) {
        $rank++
        $live=$active -and $active.Requests -contains $ticket.Id
        $wait=Read-QueueRecord Wait $ticket.Id
        $reason=if ($live) {'Running'}
            elseif ($active) {"Running $($active.Kind) $($active.Id)"}
            elseif ($turn.Id -ne $ticket.Id) {"Ahead: $($turn.Kind) $($turn.Id)"}
            elseif ($blockers.Count) {"External processes: "+($blockers -join ', ')}
            elseif ($memory -and $ticket.RequiredMB -and ($memory.AvailableMB -lt $ticket.RequiredMB -or $memory.CommitFreeMB -lt [Math]::Max([int]$ticket.RequiredMB,[int]$ticket.RequiredCommitMB))) {'Memory headroom'}
            elseif ($machineError) {'Resource data unavailable'}
            elseif ($wait -and (([DateTime]::UtcNow-([datetime]$wait.ObservedUtc).ToUniversalTime()).TotalSeconds -lt 65)) {$wait.Reason}
            else {'Awaiting admission'}
        $age=Get-FpsV3Age $ticket
        $queued=if ($live) {[Math]::Max(0.0,(([datetime]$active.StartedUtc).ToUniversalTime().Ticks-[long]$ticket.Id.Substring(0,19))/10000000.0)} else {$age}
        $reviews=if ($ticket.Revision -in '3.2','3.3','3.4','3.5' -and $ticket.Kind -in 'Editor','Native') {Get-FpsV32Passes $ticket.Id}
        $next=$ticket.Id -eq $turn.Id
        $strategy=if ($live) {$active.Admission}
            elseif ($next -and $remaining[0].Id -ne $ticket.Id) {
                if ($remaining[0].Revision -notin '3.2','3.3','3.4','3.5') {'Legacy'} elseif ($reviews -ge 2) {'TwoReviews'} else {'AgedBuild'}
            } elseif ($next) {'FIFO'}
        [pscustomobject]@{
            Revision=$ticket.Revision;Next=$next;Priority=$strategy;ReviewTurns=$reviews
            ReuseOffer=if ($ticket.Revision -eq '3.5') {(Read-QueueRecord Offers35 $ticket.Id).Producer} elseif ($ticket.Revision -eq '3.4') {(Read-QueueRecord Offers34 $ticket.Id).Producer} elseif ($ticket.Revision -eq '3.3') {(Read-QueueRecord Offers33 $ticket.Id).Producer} else {(Read-QueueRecord Offers32 $ticket.Id).Producer}
            WaitCredit=$ticket.WaitCredit;Stage=$ticket.Stage;Series=$ticket.Series
            SecondsToPriority=if ($priority -and $ticket.Id -eq $priority.Id -and !$next -and $reviews -lt 2) {[Math]::Max(0.0,[Math]::Ceiling(60-$age-[double]$ticket.WaitCredit))} else {$null}
            RequiredMB=$ticket.RequiredMB;RequiredCommitMB=$ticket.RequiredCommitMB;RequiredVRAM=$ticket.RequiredVRAM
            Rank=$rank;Id=$ticket.Id;Kind=$ticket.Kind;Client=$ticket.Client;Label=$ticket.Label
            Protocol=if ($ticket.Protocol) {$ticket.Protocol} else {2}
            State=if ($live) {'Running'} else {'Queued'}
            WaitSeconds=[Math]::Round($queued,1);LongWait=(!$live -and $age -ge 120)
            Reason=$reason;LastWait=$wait.Reason;ObservedUtc=$wait.ObservedUtc
            SubmittedUtc=$ticket.SubmittedUtc;DeadlineUtc=$ticket.DeadlineUtc
        }
    }
)
$result=Read-QueueRecord Results $RequestId
$selected=$all|Where-Object Id -eq $RequestId|Select-Object -First 1
$batch=if ($result.Batch) {Read-QueueRecord Batches $result.Batch}
    elseif ($active -and $active.Requests -contains $RequestId) {$active}
$kind=if ($batch) {$batch.Kind} elseif ($selected) {$selected.Kind} else {$result.Kind}
$state=if ($result) {$result.State} elseif ($selected) {$selected.State} elseif ($RequestId) {'NoLiveRequest'} else {'Idle'}
$log=if ($result) {$result.Log} elseif ($batch -and $kind -in 'Editor','Recovery') {"$fpsV2Logs/build-$($batch.Id).log"}
$progress='';$firstError='';$lastWrite=$null;$logError=''
if (!$result.Reused -and $log -and (Test-Path -LiteralPath $log -PathType Leaf)) {
    $lastWrite=[IO.File]::GetLastWriteTimeUtc($log).ToString('o')
    if ($kind -in 'Editor','Recovery') {
        try {
            foreach ($line in (Read-FpsBuildLog -Path $log)) {
                if ($line -match '^\[(\d+)/(\d+)\]') {$progress=$line}
                if (!$firstError -and $line -match 'error (C|LNK|MSB|UBT)\d+|:\s*error:|fatal error') {$firstError=$line.Substring(0,[Math]::Min(400,$line.Length))}
            }
        } catch [IO.IOException] { $logError=$_.Exception.Message }
          catch [UnauthorizedAccessException] { $logError=$_.Exception.Message }
    }
}
$pace35=$null;$resources35=$null
if ($log -and !$result.Reused -and $kind -in 'Editor','Recovery') {
    try {$pace35=Get-FpsBuildPace $log $result} catch {$logError=$_.Exception.Message}
    $resources35=[IO.Path]::ChangeExtension($log,'resources.jsonl')
    if (![IO.File]::Exists($resources35)) {$resources35=$null}
}
$summary=[pscustomobject]@{
    Request=$RequestId;State=$state;PendingCount=$pending.Count;QueueIndex=[int]$selected.Rank;Batch=$batch.Id;Kind=$kind
    WaitSeconds=if ($selected) {$selected.WaitSeconds} else {$result.WaitSeconds}
    Reason=$selected.Reason;RunningBatch=$active.Id;LongWaitCount=@($all|Where-Object LongWait).Count
    Revision=if ($result) {$result.Revision} elseif ($selected) {$selected.Revision} else {$batch.Revision}
    Label=if ($selected) {$selected.Label} elseif ($result.Label) {$result.Label} else {$batch.Label}
    NextAdmission=$turn.Id;Admission=if ($result) {$result.Admission} else {$selected.Priority}
    Reused=[bool]$result.Reused;ReuseMode=$result.ReuseMode;ReusedFrom=$result.ReusedFrom
    LinkedModule=$result.LinkedModule;OriginalLinkedModule=$result.OriginalLinkedModule
    OriginalActions=$result.OriginalActions;OriginalLog=$result.OriginalLog;ReuseOffer=$selected.ReuseOffer
    Completed=if ($result) {$result.Completed} else {$pace35.Done}
    Total=if ($result) {$result.Total} else {$pace35.Total}
    NativeExitCode=$result.NativeExitCode;CppCompleted=$pace35.Cpp
    ActionsPerMinute=$pace35.PerMin;CppPerMinute=$pace35.CppPerMin
    ActionsLast60s=$pace35.Last60;CppLast60s=$pace35.CppLast60
    EstimatedActionSeconds=$pace35.RemainingSeconds;ResourceLog=$resources35
    RunSeconds=if ($result) {$result.RunSeconds} elseif ($batch) {[Math]::Round(([DateTime]::UtcNow-([DateTime]$batch.StartedUtc).ToUniversalTime()).TotalSeconds,1)} else {$null}
    BuildSeconds=$result.BuildSeconds
    WaitCredit=if ($result) {$result.WaitCredit} else {$selected.WaitCredit}
    PreReadSeconds=if ($result) {$result.PreReadSeconds} else {$batch.PreReadSeconds}
    WarmInputsUsed=$result.WarmInputsUsed;PreparationSeconds=$result.PreparationSeconds
    ReuseLookup=$result.ReuseLookup;ProofSeconds=$result.ProofSeconds;ProofStatus=$result.ProofStatus;SourcesChanged=$result.SourcesChanged
    Series=if ($result) {$result.Series} else {$selected.Series}
    Stage=if ($result) {$result.Stage} else {$selected.Stage}
    WindowPolicy=$result.WindowPolicy;Steps=$result.Steps;FailedStep=$result.FailedStep
    PublicationMayHaveStarted=$result.PublicationMayHaveStarted
    Merged=(!$result.Reused -and $batch.Requests.Count -gt 1)
    Delivery=if ($result.Reused) {$result.ReuseMode}
        elseif ($result -and $kind -eq 'Editor' -and $result.State -eq 'Succeeded') {
            if ($result.LinkedModule) {'Linked'}
            elseif ($result.Total -eq 0 -and $result.ReportedSuccess) {'UpToDate'}
            else {'Native'}
        } else {$null}
    StartedUtc=if ($result) {$result.StartedUtc} else {$batch.StartedUtc}
    ActionsLimit=if ($result) {$result.Workers} else {$batch.Workers}
    LastAction=$progress;FirstError=$firstError
    ExitCode=$result.ExitCode;Detail=$result.Detail;Log=$log;LogWriteUtc=$lastWrite
    ResourceUsers=$blockers;Memory=$memory;ResourceError=$machineError;Queue=$all
    OutsideWindow=$external;LogReadError=$logError;RetryOf=if ($result) {$result.RetryOf} else {$batch.RetryOf}
    ObservedDuringBuild=$result.OutsideWindow
    LockedOutput=$result.LockedOutput;RetryableLink=$result.RetryableLink
}
if ($Json) {$summary|ConvertTo-Json -Depth 6}
elseif ($List) {
    $all|Format-Table Rank,Kind,Stage,State,WaitSeconds,LongWait,Next,ReviewTurns,Priority,Client,Reason,Label -Wrap
    if ($external.Count) {Write-Warning 'UE process outside the running batch';$external|Format-Table -Wrap}
    if ($logError) {Write-Warning $logError}
    if ($machineError) {Write-Warning $machineError}
}
else {$summary|Select-Object -Property * -ExcludeProperty Queue|Format-List}
