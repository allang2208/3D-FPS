# Scheduler policy. The V2 index, execution mutex and on-disk queue are the handover protocol.
# Never start work from a record. Only the original caller owns the script block.
function Get-FpsV3Age($Ticket) {
    # Both PS 5.1 and 7 parse JSON times, but not always with the same DateTimeKind.
    $ticks=[long]$Ticket.Id.Substring(0,19)
    return [Math]::Max(0.0,([DateTime]::UtcNow.Ticks-$ticks)/10000000.0)
}
function Get-FpsLegacyTurn([object[]]$Tickets) {
    if (!$Tickets.Count) {return}
    $head=$Tickets[0]
    # Legacy jobs have no protocol field. Never overtake a legacy ticket, asset write,
    # package or recovery. Permit one build between read-only review groups.
    if ($head.Protocol -eq 3 -and $head.Kind -eq 'Review' -and
        (Get-FpsV3Age $head) -lt 300 -and
        !(Test-Path -LiteralPath "$fpsV2Queue/Yielded/$($head.Id).json")) {
        foreach ($candidate in $Tickets) {
            if ($candidate.Protocol -ne 3) {break}
            if ($candidate.Kind -eq 'Review') {continue}
            if ($candidate.Kind -in 'Editor','Native' -and (Get-FpsV3Age $candidate) -ge 30) {
                return $candidate
            }
            break
        }
    }
    return $head
}
# Count only read-only windows ahead of the first waiting compiler. A mutation
# boundary resets eligibility. Each pass record belongs to a single request.
function Get-FpsV32BuildCandidate([object[]]$Tickets) {
    foreach ($t in $Tickets) {
        if ($t.Revision -notin '3.2','3.3','3.4','3.5' -or $t.Revision -ne $Tickets[0].Revision) {return}
        if ($t.Kind -eq 'Review' -and $t.Revision -in '3.3','3.4','3.5' -and $t.AssetMutex) {return}
        if ($t.Kind -eq 'Review') {continue}
        if ($t.Kind -in 'Editor','Native') {return $t}
        return
    }
}
function Get-FpsV32Passes([string]$Id) {
    if ([IO.File]::Exists("$fpsV2Queue/ReviewTurns32/$Id.2.json")) {return 2}
    if ([IO.File]::Exists("$fpsV2Queue/ReviewTurns32/$Id.1.json")) {return 1}
    return 0
}
function Get-FpsV3Turn([object[]]$Tickets) {
    if (!$Tickets.Count) {return}
    $head=$Tickets[0]
    # An old caller still makes its own admission decision using its loaded code.
    # Mirror that decision until the old prefix has drained.
    if ($head.Revision -notin '3.2','3.3','3.4','3.5') {return Get-FpsLegacyTurn $Tickets}
    if ($head.Kind -ne 'Review' -or [IO.File]::Exists("$fpsV2Queue/Yielded/$($head.Id).json")) {return $head}
    $candidate=Get-FpsV32BuildCandidate $Tickets
    if ($candidate -and (((Get-FpsV3Age $candidate)+[double]$candidate.WaitCredit) -ge 60 -or (Get-FpsV32Passes $candidate.Id) -ge 2)) {
        return $candidate
    }
    return $head
}
function Get-FpsV3Running([object[]]$Tickets) {
    foreach ($t in $Tickets) {
        $path="$fpsV2Queue/Batches/$($t.Id).json"
        if ([IO.File]::Exists($path) -and ![IO.File]::Exists("$fpsV2Queue/Results/$($t.Id).json")) {
            return ([IO.File]::ReadAllText($path) | ConvertFrom-Json)
        }
    }
}
function Set-FpsV3Wait($Ticket,[string]$Reason) {
    $dst="$fpsV2Queue/Wait/$($Ticket.Id).json"
    $record=[ordered]@{Reason=$Reason;ObservedUtc=[DateTime]::UtcNow.ToString('o')}
    $tmp="$dst.$PID.tmp"
    [IO.File]::WriteAllText($tmp,($record|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
    try {
        if ([IO.File]::Exists($dst)) {[IO.File]::Replace($tmp,$dst,[System.Management.Automation.Language.NullString]::Value)}
        else {[IO.File]::Move($tmp,$dst)}
    } catch [IO.IOException] {
        # A status reader can briefly hold the old file. No job depends on progress IO.
        if ([IO.File]::Exists($tmp)) {[IO.File]::Delete($tmp)}
    }
}
function Get-FpsV3Parent {
    # Synchronous child tools share the caller's window, never create a ticket behind it.
    $outer=$env:FPSGAME_QUEUE_BATCH
    if (!$outer -or $outer -notmatch '^\d{19}-[a-f0-9]{32}$') {return}
    if (![IO.File]::Exists("$fpsV2Queue/Leases/$outer.live") -or
        ![IO.File]::Exists("$fpsV2Queue/Batches/$outer.json") -or
        [IO.File]::Exists("$fpsV2Queue/Results/$outer.json")) {return}
    $batch=[IO.File]::ReadAllText("$fpsV2Queue/Batches/$outer.json")|ConvertFrom-Json
    if ($batch.Id -ne $outer -or $batch.Protocol -ne 3) {return}
    $current=$PID
    for ($depth=0;$depth -lt 20 -and $current;$depth++) {
        if ($current -eq $batch.Owner) {return $batch}
        $current=(Get-CimInstance Win32_Process -Filter "ProcessId=$current" -ErrorAction Stop).ParentProcessId
    }
}
function Invoke-FpsV3Work($Job,[scriptblock]$Body) {
    $previous=$env:FPSGAME_QUEUE_BATCH
    $priorBudget=$env:FPSGAME_QUEUE_WORKERS
    try {
        $env:FPSGAME_QUEUE_BATCH=$Job.Id
        $env:FPSGAME_QUEUE_WORKERS=[string]$Job.Workers
        $outcome=& $Body $Job
        if ($outcome -isnot [System.Collections.IDictionary] -or !$outcome.Contains('ExitCode')) {
            throw 'Worker did not return a result.'
        }
        return $outcome
    } finally {
        $env:FPSGAME_QUEUE_BATCH=$previous
        $env:FPSGAME_QUEUE_WORKERS=$priorBudget
    }
}
function Invoke-FpsV3Queue {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][ValidateSet('Editor','Recovery','Commandlet','Package','Review','Native')][string]$Kind,
        [Parameter(Mandatory)][string]$Key,
        [Parameter(Mandatory)][scriptblock]$Work,
        [ValidateRange(0,60)][int]$MergeSeconds=3,
        [ValidateRange(1,64)][int]$MaxActions=16,
        [ValidateRange(1,1440)][int]$WaitMinutes=120,
        [ValidateRange(4096,131072)][int]$RequiredMB=5120,
        [switch]$WaitForEditor,[switch]$AllEditors,[switch]$AssetMutex,
        [string]$Label,
        [string]$RetryOf,
        [string]$ReuseKey,
        [ValidateRange(0,1048576)][int]$RequiredCommitMB=0,
        [hashtable]$ReviewProfile,[switch]$QARender,
        [scriptblock]$Prepare,
        [string]$Series,[string]$Stage
    )
    $RequiredCommitMB=[Math]::Max($RequiredCommitMB,$RequiredMB)
    $parentBatch=Get-FpsV3Parent
    if ($parentBatch) {
        if ($AssetMutex -and !$parentBatch.AssetMutex) {
            throw 'A nested asset operation needs -AssetMutex on the outer queue request.'
        }
        if ($parentBatch.Kind -eq 'Review' -and $Kind -ne 'Review') {
            throw 'Submit writes and builds outside a read-only review group.'
        }
        $inner=$parentBatch.PSObject.Copy()
        $inner.Workers=[Math]::Min([int]$inner.Workers,$MaxActions)
        $nested=Invoke-FpsV3Work $inner $Work
        $nested['Batch']=$inner.Id
        $nested['Workers']=$inner.Workers
        return [pscustomobject]$nested
    }
    foreach ($sub in 'Pending','Leases','History','Results','Batches','Wait','Yielded','ReviewTurns32','Offers35') {
        [void][IO.Directory]::CreateDirectory("$fpsV2Queue/$sub")
    }
    $waitCredit=0
    if ($Kind -eq 'Editor' -and $ReuseKey -and $RetryOf -match '^\d{19}-[a-f0-9]{32}$') {
        try {
            $earlier=[IO.File]::ReadAllText("$fpsV2Queue/Results/$RetryOf.json")|ConvertFrom-Json
            if ($earlier.Kind -eq 'Editor' -and $earlier.State -eq 'InputsChanged' -and $earlier.Revision -eq '3.5' -and
                $earlier.Family -ceq $ReuseKey -and !$earlier.RetryOf) {
                $waitCredit=[Math]::Min(60.0,[Math]::Max(0.0,[double]$earlier.WaitSeconds))
            }
        } catch {Write-Verbose "No priority carry-over: $_"}
    }
    $index=[Threading.Mutex]::new($false,$fpsV2QueueName)
    $window=[Threading.Mutex]::new($false,$fpsV2WindowName)
    $port=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
    $lease=$null
    try {
        if (!(Enter-FpsV2Mutex $index 30000)) {throw 'Scheduler index busy.'}
        try {
            $submitted=[DateTime]::UtcNow
            $id=$submitted.Ticks.ToString('D19')+'-'+[Guid]::NewGuid().ToString('N')
            $lease=[IO.FileStream]::new("$fpsV2Queue/Leases/$id.live",[IO.FileMode]::CreateNew,[IO.FileAccess]::ReadWrite,[IO.FileShare]::Read,1,[IO.FileOptions]::DeleteOnClose)
            $ticket=[ordered]@{
                Id=$id;Client=$PID;Protocol=3;Revision='3.5';Series=$Series;Stage=$Stage;Kind=$Kind;Label=$Label;RetryOf=$RetryOf;SubmittedUtc=$submitted.ToString('o')
                Key="v3.5|$Key|$RequiredMB|$RequiredCommitMB|$MaxActions|$AssetMutex|$AllEditors|$WaitForEditor|$ReuseKey"
                ReuseKey=$ReuseKey;WaitCredit=$waitCredit;AssetMutex=[bool]$AssetMutex
                AllEditors=[bool]$AllEditors;MaxActions=$MaxActions;WaitForEditor=[bool]$WaitForEditor
                RequiredMB=$RequiredMB;RequiredCommitMB=$RequiredCommitMB;RequiredVRAM=$ReviewProfile.Gpu
                DeadlineUtc=$submitted.AddMinutes($WaitMinutes).ToString('o')
            }
            Write-FpsV2Record "$fpsV2Queue/Pending/$id.json" $ticket
        } finally {$index.ReleaseMutex()}
        $answer="$fpsV2Queue/Results/$id.json"
        $warm=$null;$scanAttempted=$false;$warmSeconds=0.0
        $lastReason='';$lastUpdate=-60
        $clock=[Diagnostics.Stopwatch]::StartNew()
        Write-Host "[queue-v3.5] $Kind $id  result=$answer"
        while ($true) {
            if ([IO.File]::Exists($answer)) {return ([IO.File]::ReadAllText($answer)|ConvertFrom-Json)}
            $reason='';$failure='';$workers=0;$samples=@()
            if (!(Enter-FpsV2Mutex $index 10000)) {continue}
            try {
                if ([IO.File]::Exists($answer)) {continue}
                $waiting=@(Get-FpsV2Pending)
                $running=Get-FpsV3Running $waiting
                $turn=Get-FpsV3Turn $waiting
                if ($running -and $running.Requests -contains $id) {
                    $reason="Merged into $($running.Id)"
                } elseif ($clock.Elapsed.TotalMinutes -ge $WaitMinutes) {
                    # Deadline starts at submission. No running or merged work is interrupted.
                    $timeout=[ordered]@{Id=$id;Protocol=3;Revision='3.5';Series=$Series;Stage=$Stage;Label=$Label;Kind=$Kind;State='TimedOut';ExitCode=75
                        Detail="Queue deadline reached. Last wait: $lastReason";EndedUtc=[DateTime]::UtcNow.ToString('o')
                        WaitSeconds=[Math]::Round($clock.Elapsed.TotalSeconds,2)}
                    Write-FpsV2Record $answer $timeout
                    [IO.File]::Move("$fpsV2Queue/Pending/$id.json","$fpsV2Queue/History/$id.json")
                    return [pscustomobject]$timeout
                } elseif ($running) {$reason="Running $($running.Kind) $($running.Id)"}
                elseif (!$turn -or $turn.Id -ne $id) {$reason="Ahead: $($turn.Kind) $($turn.Id)"}
            } finally {$index.ReleaseMutex()}
            if (!$reason) {
                $busy=@(Get-FpsV2Blocker -AllEditors:$AllEditors -AllCompilers:($Kind -ne 'Editor'))
                if ($busy.Count) {
                    $reason='Waiting for '+(($busy | ForEach-Object {"$($_.Name)#$($_.ProcessId)"}) -join ', ')
                    if (!$WaitForEditor -and $busy.Kind -contains 'Interactive') {
                        $failure=$reason+'. No processes stopped.'; $reason=''
                    }
                } elseif ($Kind -in 'Editor','Recovery' -and ($locked=@(Get-FpsEditorOutputBlocker))) {
                    $reason='Waiting for occupied editor output: '+($locked -join ', ')
                } else {
                    for ($i=0;$i -lt 3;$i++) {
                        if ($i) {
                            $sleepMs=650-[int]$interval.ElapsedMilliseconds
                            if ($sleepMs -gt 0) {Start-Sleep -Milliseconds $sleepMs}
                        }
                        $samples+=Get-FpsV2Resources -QARender:$QARender
                        $interval=[Diagnostics.Stopwatch]::StartNew()
                        # Only the eligible head can pre-read. Do not hold the admission
                        # index, work window or port. Charge time against the merge delay.
                        if (!$i -and !$samples[0].QAPlay -and !$scanAttempted -and $Prepare -and $ReuseKey -and
                            $samples[0].AvailableMB -ge $RequiredMB -and $samples[0].CommitFreeMB -ge $RequiredCommitMB -and
                            $samples[0].PagesOutSec -lt 1024) {
                            $scanAttempted=$true
                            try {$warm=& $Prepare}
                            catch {Write-Verbose "Pre-read skipped: $_";$warm=$null}
                            $warmSeconds=[Math]::Round($interval.Elapsed.TotalSeconds,3)
                        }
                    }
                    $workers=Get-FpsV2Workers $samples $MaxActions
                    $qaDelay=Get-FpsQAPlayDelay $samples $RequiredMB $RequiredCommitMB
                    if ($qaDelay) {
                        $reason=$qaDelay
                    } elseif ($workers -lt 1 -or ($samples|Measure-Object AvailableMB -Minimum).Minimum -lt $RequiredMB -or
                        ($samples|Measure-Object CommitFreeMB -Minimum).Minimum -lt $RequiredCommitMB) {
                        $reason="Waiting for memory headroom (RAM $RequiredMB MB, commit $RequiredCommitMB MB)"
                    } elseif ($ReviewProfile) {
                        $reason=Get-FpsReviewDelay $ReviewProfile $samples[-1]
                    } elseif ($Kind -eq 'Editor' -and $clock.Elapsed.TotalSeconds -lt $MergeSeconds) {
                        $left=$MergeSeconds-$clock.Elapsed.TotalSeconds
                        if ($left -gt 1.75) {$reason='Collecting compatible requests'}
                        elseif ($left -gt 0) {Start-Sleep -Milliseconds ([int][Math]::Ceiling(1000*$left))}
                    }
                }
            }
            if ($reason) {
                if ($lastReason -ne $reason -or $clock.Elapsed.TotalSeconds-$lastUpdate -ge 60) {
                    Set-FpsV3Wait $ticket $reason
                    $lastUpdate=$clock.Elapsed.TotalSeconds
                    $notice=if ($lastUpdate -ge 120) {'long wait'} else {'queue'}
                    Write-Host "[$notice] $([int]$lastUpdate)s $reason"
                    $lastReason=$reason
                }
                # The head stays responsive. Deep followers don't rescan every 900 ms.
                if ($reason.StartsWith('Ahead:') -and $waiting.Count -gt 3 -and $waiting[1].Id -ne $id) {
                    Start-Sleep -Milliseconds (Get-Random -Minimum 1550 -Maximum 2300)
                } else {Start-Sleep -Milliseconds 750}
                continue
            }
            $held=$false;$portHeld=$false
            try {
                if (!$failure) {
                    $held=Enter-FpsV2Mutex $window 1000
                    if (!$held) {Set-FpsV3Wait $ticket 'Shared work window occupied';continue}
                    if ($AssetMutex) {
                        $portHeld=Enter-FpsV2Mutex $port 0
                        if (!$portHeld) {Set-FpsV3Wait $ticket 'Waiting for asset port 8000';continue}
                    }
                    if (@(Get-FpsV2Blocker -AllEditors:$AllEditors -AllCompilers:($Kind -ne 'Editor')).Count) {continue}
                    if ($Kind -in 'Editor','Recovery' -and @(Get-FpsEditorOutputBlocker).Count) {continue}
                    $samples+=Get-FpsV2Resources -QARender:$QARender
                    $workers=Get-FpsV2Workers $samples $MaxActions
                    if (Get-FpsQAPlayDelay $samples $RequiredMB $RequiredCommitMB) {continue}
                    if ($workers -lt 1 -or $samples[-1].AvailableMB -lt $RequiredMB -or $samples[-1].CommitFreeMB -lt $RequiredCommitMB) {continue}
                }
                if (!(Enter-FpsV2Mutex $index 10000)) {continue}
                try {
                    $waiting=@(Get-FpsV2Pending)
                    $turn=Get-FpsV3Turn $waiting
                    if (!$turn -or $turn.Id -ne $id -or (Get-FpsV3Running $waiting) -or $clock.Elapsed.TotalMinutes -ge $WaitMinutes) {continue}
                    $members=@($id)
                    $retryMap=@{};$retryMap[$id]=$RetryOf
                    if ($Kind -eq 'Editor' -and !$failure) {
                        $begun=$false
                        foreach ($other in $waiting) {
                            if (!$begun) {$begun=$other.Id -eq $id;continue}
                            if ($other.Kind -ne $Kind -or $other.Revision -ne '3.5') {break}
                            if ($other.Key -cne $ticket.Key) {
                                # A normal incremental retry may join a compatible adjacent
                                # producer. Never weaken a port or editor admission check.
                                if ((!$other.RetryOf -and !$RetryOf) -or !$ReuseKey -or $other.ReuseKey -cne $ReuseKey -or
                                    $other.AssetMutex -ne [bool]$AssetMutex -or ($other.AllEditors -and !$AllEditors) -or
                                    $other.MaxActions -lt 1) {break}
                            }
                            if (([DateTime]$other.DeadlineUtc).ToUniversalTime() -le [DateTime]::UtcNow) {break}
                            $workers=[Math]::Min($workers,[int]$other.MaxActions)
                            $retryMap[$other.Id]=$other.RetryOf
                            $members+=$other.Id
                        }
                    }
                    $admissionReason='FIFO'
                    if ($Kind -eq 'Review' -and !$failure) {
                        $nextBuild=Get-FpsV32BuildCandidate $waiting
                        if ($nextBuild) {
                            $passes=Get-FpsV32Passes $nextBuild.Id
                            if ($passes -lt 2) {
                                Write-FpsV2Record "$fpsV2Queue/ReviewTurns32/$($nextBuild.Id).$($passes+1).json" @{Review=$id}
                            }
                        }
                    }
                    if ($waiting[0].Id -ne $id -and !$failure) {
                        $admissionReason=if ((Get-FpsV32Passes $id) -ge 2) {'TwoReviews'} else {'AgedBuild'}
                        Write-FpsV2Record "$fpsV2Queue/Yielded/$($waiting[0].Id).json" @{Build=$id}
                    }
                    $playBudget=$samples | Where-Object {$_.QAPlay} | Select-Object -Last 1 -ExpandProperty QAPlay
                    $batch=[pscustomobject]@{
                        QAPlay=$playBudget
                        Id=$id;Kind=$Kind;Key=$ticket.Key;Requests=$members;Workers=$workers;Protocol=3;Revision='3.5';Series=$Series;Stage=$Stage;Label=$Label
                        RetryOf=$RetryOf;ReuseKey=$ReuseKey;Admission=$admissionReason;WaitCredit=$waitCredit;PreReadSeconds=$warmSeconds
                        StartedUtc=[DateTime]::UtcNow.ToString('o');SubmittedUtc=$ticket.SubmittedUtc
                        WaitSeconds=[Math]::Round($clock.Elapsed.TotalSeconds,2);Memory=$samples;Owner=$PID
                        RequiredMB=$RequiredMB;RequiredCommitMB=$RequiredCommitMB
                        AssetMutex=[bool]$AssetMutex
                    }
                    Write-FpsV2Record "$fpsV2Queue/Batches/$id.json" $batch
                } finally {$index.ReleaseMutex()}
                $result=[ordered]@{Batch=$id;QAPlay=$batch.QAPlay;Protocol=3;Revision='3.5';Series=$Series;Stage=$Stage;Kind=$Kind;Label=$ticket.Label;RetryOf=$RetryOf;Requests=$members;Workers=$workers
                    Admission=$admissionReason;Reused=$false;Family=$ReuseKey;WaitCredit=$waitCredit;PreReadSeconds=$warmSeconds
                    StartedUtc=$batch.StartedUtc;WaitSeconds=$batch.WaitSeconds;State='Blocked';ExitCode=75;Detail=$failure}
                if (!$failure) {
                    Write-Host "[queue-v3.5] Admitted $Kind $id, $($members.Count) request(s), $workers workers"
                    try {
                        if ($warm) {$batch|Add-Member -NotePropertyName WarmInputs -NotePropertyValue $warm}
                        $outcome=Invoke-FpsV3Work $batch $Work
                        foreach ($field in $outcome.Keys) {$result[$field]=$outcome[$field]}
                    } catch {$result.State='WorkerError';$result.ExitCode=1;$result.Detail=$_.Exception.Message}
                }
                $result['EndedUtc']=[DateTime]::UtcNow.ToString('o')
                $result['RunSeconds']=[Math]::Round(([DateTime]::Parse($result.EndedUtc)-[DateTime]::Parse($batch.StartedUtc)).TotalSeconds,2)
                if (!(Enter-FpsV2Mutex $index 30000)) {throw 'Could not store batch result.'}
                try {
                    foreach ($member in $members) {
                        $result['RequestId']=$member
                        $result['RetryOf']=$retryMap[$member]
                        if (![IO.File]::Exists("$fpsV2Queue/Results/$member.json")) {
                            $result['WaitSeconds']=[Math]::Round(([DateTime]::Parse($batch.StartedUtc).ToUniversalTime().Ticks-[long]$member.Substring(0,19))/10000000.0,2)
                            Write-FpsV2Record "$fpsV2Queue/Results/$member.json" $result
                        }
                        if ([IO.File]::Exists("$fpsV2Queue/Pending/$member.json")) {
                            [IO.File]::Move("$fpsV2Queue/Pending/$member.json","$fpsV2Queue/History/$member.json")
                        }
                    }
                    if ($Kind -eq 'Editor' -and $result.State -eq 'Succeeded' -and $result.ReuseKey) {
                        try {Publish-FpsV32Build $result}
                        catch {Write-Warning "Result sharing skipped; unserved callers stay queued. $_"}
                    }
                } finally {$index.ReleaseMutex()}
                return ([IO.File]::ReadAllText($answer)|ConvertFrom-Json)
            } finally {
                if ($portHeld) {$port.ReleaseMutex()}
                if ($held) {$window.ReleaseMutex()}
            }
        }
    } finally {
        if ($lease) {$lease.Dispose()}
        $index.Dispose();$window.Dispose();$port.Dispose()
    }
}
