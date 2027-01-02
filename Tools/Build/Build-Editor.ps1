param(
    [string]$EngineRoot = 'E:/Program Files (x86)/UE_5.8',
    [switch]$RecompileGameplay,
    [switch]$ModuleOnly,
    [switch]$FullGather,
    [switch]$CollectAllErrors,
    [string]$ReceiptPath,
    [switch]$WaitForEditor,
    [switch]$AllEditors,
    [switch]$AssetMutex,
    [ValidateRange(1,64)][int]$MaxParallelActions=16,
    [ValidateRange(0,60)][int]$MergeSeconds=3,
    [ValidateRange(1,1440)][int]$WaitMinutes=120,
    [switch]$NoResultReuse
)
$ErrorActionPreference='Stop'
. "$PSScriptRoot/BuildWindow.ps1"
. "$PSScriptRoot/BuildInputs.ps1"
. "$PSScriptRoot/BuildReuse.ps1"
. "$PSScriptRoot/BuildMetrics.ps1"
$projectRoot=$fpsV2Root
$projectFile=Join-Path $projectRoot 'FPSGAME.uproject'
$logDirectory=$fpsV2Logs
$buildBatch=(Get-Item -LiteralPath (Join-Path $EngineRoot 'Engine/Build/BatchFiles/Build.bat')).FullName
$buildFlavor=if ($RecompileGameplay) {'Recovery'} else {'Editor'}
$limit=$MaxParallelActions
if ($RecompileGameplay -and $ModuleOnly) {throw 'Recovery requires the complete editor target.'}
if ($RecompileGameplay) { $MergeSeconds=0 }

function Format-FpsCmdArg([string]$Arg) {
    if ([string]::IsNullOrEmpty($Arg)) { return '""' }
    if ($Arg -notmatch '[\s"]') { return $Arg }
    return '"' + ($Arg -replace '"', '\"') + '"'
}

function Stop-FpsBuildProcessTree([Diagnostics.Process]$RootProc, [DateTime]$FloorUtc) {
    if (!$RootProc) { return }
    $rootId = 0
    try { $rootId = $RootProc.Id } catch { return }
    if ($rootId -le 0) { return }
    try {
        $all = @(Get-CimInstance Win32_Process -Property ProcessId,ParentProcessId,CreationDate -ErrorAction SilentlyContinue)
        $children = @{}
        $created = @{}
        foreach ($p in $all) {
            $pp = [int]$p.ParentProcessId
            $cp = [int]$p.ProcessId
            if (!$children.ContainsKey($pp)) { $children[$pp] = [Collections.Generic.List[int]]::new() }
            $children[$pp].Add($cp)
            if ($p.CreationDate) { $created[$cp] = $p.CreationDate.ToUniversalTime() }
        }
        $tree = [Collections.Generic.List[int]]::new()
        $queue = [Collections.Generic.Queue[int]]::new()
        $visited = [Collections.Generic.HashSet[int]]::new()
        $queue.Enqueue($rootId)
        [void]$visited.Add($rootId)
        while ($queue.Count -gt 0) {
            $cur = $queue.Dequeue()
            $tree.Add($cur)
            if ($children.ContainsKey($cur)) {
                foreach ($ch in $children[$cur]) {
                    if ($visited.Contains($ch)) { continue }
                    if ($created.ContainsKey($ch) -and $created[$ch] -lt $FloorUtc.AddSeconds(-10)) { continue }
                    [void]$visited.Add($ch)
                    $queue.Enqueue($ch)
                }
            }
        }
        for ($i = $tree.Count - 1; $i -ge 0; $i--) {
            $targetPid = $tree[$i]
            if ($targetPid -eq $PID) { continue }
            try {
                $pr = [Diagnostics.Process]::GetProcessById($targetPid)
                if (!$pr.HasExited) { $pr.Kill() }
            } catch {}
        }
    } catch {}
    try {
        if (!$RootProc.HasExited) {
            $tk = Start-Process -FilePath 'taskkill.exe' -ArgumentList @('/PID', [string]$rootId, '/T', '/F') -NoNewWindow -PassThru -ErrorAction SilentlyContinue
            if ($tk) { [void]$tk.WaitForExit(5000) }
        }
    } catch {}
    try { [void]$RootProc.WaitForExit(8000) } catch {}
}

function Invoke-FpsEditorBatch($Job) {
    $buildLog=Join-Path $logDirectory ("build-"+$Job.Id+".log")
    $scanTimer=[Diagnostics.Stopwatch]::StartNew()
    $proofLookup='NotEligible'
    $canShare=[bool]$Job.ReuseKey -and $Job.Kind -eq 'Editor' -and !$nestedBuild
    if ($canShare) {
        try {$canShare=(Get-FpsV32Recipe $projectRoot $EngineRoot ([bool]$AssetMutex)) -ceq $Job.ReuseKey}
        catch {$canShare=$false}
    }
    $warmHit=$false
    $before=$null
    if ($canShare -and $Job.WarmInputs.Snapshot.NativeDigest -and
        ([DateTime]::UtcNow-$Job.WarmInputs.At).TotalSeconds -lt 8) {
        $check=Get-FpsBuildInputs $projectRoot
        if ($check.Inputs -ceq $Job.WarmInputs.Snapshot.Inputs) {
            $before=$Job.WarmInputs.Snapshot
            $warmHit=$true
        }
    }
    # A diagnostics switch must not alternate the layout between two different
    # header policies. Reuse eligibility is separate from dependency gathering.
    $fullEditorScan34=(!$ModuleOnly -and !$RecompileGameplay -and !$nestedBuild -and $Job.Kind -eq 'Editor')
    if (!$before) {$before=Get-FpsBuildInputs $projectRoot -HashNative:$fullEditorScan34}
    if ($canShare) {
        try {
            $proofLookup='NoMatchingEvidence'
            $currentRecipe=$Job.ReuseKey
            $match=Get-FpsV32ReuseCandidate $Job $before $currentRecipe
            if ($match) {
                $mode=if ([IO.File]::Exists("$fpsV2Queue/Offers35/$($Job.Id).json")) {'AfterBarrier'} else {'Recent'}
                $shared=New-FpsV32SharedResult $match $Job.Id $mode
                $shared['PreparationSeconds']=[Math]::Round($scanTimer.Elapsed.TotalSeconds,3)
                $shared['WarmInputsUsed']=$warmHit
                $shared['ProofStatus']='Revalidated'
                Write-Host "[build] Revalidated $($match.Batch) ($mode). No UBT invocation."
                return $shared
            }
        } catch {$proofLookup='ReadError';Write-Verbose "Proof unavailable, running UBT normally: $_"}
    }
    $layoutDir=Join-Path $fpsV2Queue 'Layouts'
    [void][IO.Directory]::CreateDirectory($layoutDir)
    $previous=Get-ChildItem -LiteralPath $layoutDir -Filter '*.json' -File | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
    $reuse=$false
    if ($previous -and !$FullGather -and !$RecompileGameplay) {
        $last=[IO.File]::ReadAllText($previous.FullName) | ConvertFrom-Json
        $reuse=$last.Graph -eq $before.Graph -and $last.Engine -eq $buildBatch
    }
    # A failed final link can still leave valid object files. UBT alone selects them.
    if ($retryGraph -and !$RecompileGameplay -and !$FullGather) {
        $reuse=$before.Graph -eq $retryGraph
    }
    $buildArguments=@('FPSGAMEEditor','Win64','Development',"-Project=$projectFile",'-WaitMutex',
        '-NoHotReload','-NoHotReloadFromIDE',"-MaxParallelActions=$($Job.Workers)","-Log=$buildLog")
    if ($ModuleOnly) { $buildArguments+='-Module=FPSGAME' }
    if (!$reuse) {
        # No object invalidation. The module registers this dependency so both
        # removal and addition in an enumerated content root force a fresh gather.
        $stamp=Join-Path $projectRoot 'Intermediate/BuildEditorV2/Graph.stamp'
        [void][IO.Directory]::CreateDirectory((Split-Path $stamp))
        if (![IO.File]::Exists($stamp) -or [IO.File]::ReadAllText($stamp) -ne $before.Graph) {
            [IO.File]::WriteAllText($stamp, $before.Graph, [Text.UTF8Encoding]::new($false))
        }
        $buildArguments+='-NoUBTMakefiles'
    }
    if (@(Get-FpsV2Blocker -AllEditors:$AllEditors).Count -or @(Get-FpsEditorOutputBlocker).Count) {
        return [ordered]@{State='WindowChanged';ExitCode=75;Detail='Concurrent user appeared during dependency scan. UBT was not launched.'}
    }
    $scanTimer.Stop()
    if ($RecompileGameplay) {
        # Recover from mixed AFPSGAMECharacter layouts across translation units.
        # Invalidate generated object files only; retain source, Content and saves.
        $activeBuilds = @(Get-CimInstance Win32_Process | Where-Object {
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or
            $_.Name -eq 'UnrealBuildTool.exe' -or $_.Name -eq 'cl.exe' -or $_.Name -eq 'link.exe'
        })
        if ($activeBuilds.Count -gt 0) { throw 'A native build is active. No object files were removed; retry after it finishes.' }
        $recoveryDirectory = Join-Path $logDirectory ('layout-recovery-' + $Job.Id)
        New-Item -ItemType Directory -Path $recoveryDirectory -Force | Out-Null
        foreach ($file in @('UnrealEditor-FPSGAME.dll', 'UnrealEditor-FPSGAME.pdb')) {
            $binary = Join-Path $projectRoot ('Binaries/Win64/' + $file)
            if (Test-Path -LiteralPath $binary) { Copy-Item -LiteralPath $binary -Destination $recoveryDirectory }
        }
        $projectPrefix = $projectRoot.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
        $objects = @()
        foreach ($relative in @(
            'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME',
            'Plugins/ColdSteelNet/Intermediate/Build/Win64/x64/UnrealEditor/Development/ColdSteelNet'
        )) {
            $directory = [IO.Path]::GetFullPath((Join-Path $projectRoot $relative))
            if (-not $directory.StartsWith($projectPrefix, [StringComparison]::OrdinalIgnoreCase)) { throw "Recovery path is outside the project: $directory" }
            if (Test-Path -LiteralPath $directory) {
                $objects += @(Get-ChildItem -LiteralPath $directory -File -Filter '*.obj')
            }
        }
        $objects | Select-Object FullName, Length, LastWriteTimeUtc | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $recoveryDirectory 'invalidated-objects.json') -Encoding utf8
        foreach ($object in $objects) { Remove-Item -LiteralPath $object.FullName -Force }
        # Recompile directly from the current headers instead of restoring cached
        # UBA output. UHT and both modules then link into the ordinary Editor DLLs.
        $buildArguments += @('-NoUBA', '-ForceHeaderGeneration')
        Write-Host "Recompiling gameplay modules from source ($($objects.Count) generated objects invalidated). Previous DLL/PDB: $recoveryDirectory"
    }
    # UBT configuration is inherited from this process. Do not change any global XML.
    $stopKey='UnrealBuildTool_ParallelExecutor__bStopCompilationAfterErrors'
    $maxKey='UnrealBuildTool_ParallelExecutor__StopCompilationAfterNumErrors'
    $memKey='UnrealBuildTool_UnrealBuildAccelerator__bDisableWaitOnMem'
    $saved=@{}
    foreach ($keyName in $stopKey,$maxKey,$memKey) { $saved[$keyName]=[Environment]::GetEnvironmentVariable($keyName,'Process') }
    $start=[DateTime]::UtcNow
    $meterFile=[IO.Path]::ChangeExtension($buildLog,'resources.jsonl')
    $meter=$null;$meterAttempted=$false
    $nextObservation=$start
    $externalByProcess=@{}
    $tuningCfg=Get-FpsV2Tuning
    $autoFailFast=[bool]$tuningCfg.AutoFailFast -and ($env:FPSGAME_DISABLE_AUTO_FAILFAST -ne '1')
    $failFastGraceSec=[int]$tuningCfg.FailFastGraceSeconds
    $effectiveStopOnError=(!$CollectAllErrors) -or $autoFailFast
    $abortReason=''
    $abortNote=''
    $firstErrorAt=$null
    $capturedErrors=[Collections.Generic.List[string]]::new()
    $capturedErrorSet=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    Write-Host "[build] workers=$($Job.Workers) reuseGraph=$reuse failFast=$effectiveStopOnError autoEarlyStop=$autoFailFast log=$buildLog"
    $proc=$null
    try {
        [Environment]::SetEnvironmentVariable($stopKey,$effectiveStopOnError.ToString().ToLowerInvariant(),'Process')
        [Environment]::SetEnvironmentVariable($maxKey,$(if ($effectiveStopOnError) {'1'} else {'2147483647'}),'Process')
        [Environment]::SetEnvironmentVariable($memKey,'false','Process')
        $handleLine={
            param([string]$rawLine)
            Write-Host $rawLine
            if ($rawLine -match ':\s*(?:fatal\s+)?error (?:C|CS|UBT|MSB)\d+\s*:|\(\d+(?:,\d+)?\)\s*:\s*Error:\s+') {
                if (!$firstErrorAt) { $firstErrorAt=[DateTime]::UtcNow }
                $cleanErr=$rawLine.Trim()
                if ($cleanErr.Length -gt 280) { $cleanErr=$cleanErr.Substring(0,277)+'...' }
                if ($capturedErrors.Count -lt 25 -and $capturedErrorSet.Add($cleanErr)) { $capturedErrors.Add($cleanErr) }
            } elseif ($rawLine -match ':\s*(?:fatal\s+)?error LNK\d+\s*:') {
                $cleanErr=$rawLine.Trim()
                if ($cleanErr.Length -gt 280) { $cleanErr=$cleanErr.Substring(0,277)+'...' }
                if ($capturedErrors.Count -lt 25 -and $capturedErrorSet.Add($cleanErr)) { $capturedErrors.Add($cleanErr) }
            }
            if (!$meterAttempted -and ($rawLine -match '(?:executor to run |^\[\d+/)(\d{3,})(?: action|\])')) {
                $meterAttempted=$true
                $meter=Start-FpsBuildMeter $meterFile
            }
        }
        $argLine=($buildArguments | ForEach-Object { Format-FpsCmdArg ([string]$_) }) -join ' '
        $psi=[Diagnostics.ProcessStartInfo]::new()
        $psi.FileName=if ($env:ComSpec) { $env:ComSpec } else { 'cmd.exe' }
        $psi.Arguments="/d /c `"`"$buildBatch`" $argLine`""
        $psi.WorkingDirectory=(Get-Location).Path
        $psi.UseShellExecute=$false
        $psi.CreateNoWindow=$true
        $psi.RedirectStandardOutput=$true
        $psi.RedirectStandardError=$true
        $psi.StandardOutputEncoding=[Text.Encoding]::UTF8
        $psi.StandardErrorEncoding=[Text.Encoding]::UTF8
        $procStartUtc=[DateTime]::UtcNow
        $proc=[Diagnostics.Process]::Start($psi)
        $outTask=$proc.StandardOutput.ReadLineAsync()
        $errTask=$proc.StandardError.ReadLineAsync()
        $outEof=$false;$errEof=$false
        $nextCancelPoll=[DateTime]::UtcNow
        while (!$outEof -or !$errEof -or !$proc.HasExited) {
            $drained=$false
            while (!$outEof -and $outTask.IsCompleted) {
                $ln=$null
                try { $ln=$outTask.GetAwaiter().GetResult() } catch { $outEof=$true; break }
                if ($null -eq $ln) { $outEof=$true; break }
                & $handleLine $ln
                $outTask=$proc.StandardOutput.ReadLineAsync()
                $drained=$true
            }
            while (!$errEof -and $errTask.IsCompleted) {
                $ln=$null
                try { $ln=$errTask.GetAwaiter().GetResult() } catch { $errEof=$true; break }
                if ($null -eq $ln) { $errEof=$true; break }
                & $handleLine $ln
                $errTask=$proc.StandardError.ReadLineAsync()
                $drained=$true
            }
            $nowUtc=[DateTime]::UtcNow
            if (!$abortReason -and !$proc.HasExited -and $nowUtc -ge $nextCancelPoll) {
                $nextCancelPoll=$nowUtc.AddMilliseconds(250)
                $liveTune=Get-FpsV2Tuning
                $autoFailFast=[bool]$liveTune.AutoFailFast -and ($env:FPSGAME_DISABLE_AUTO_FAILFAST -ne '1')
                $failFastGraceSec=[int]$liveTune.FailFastGraceSeconds
                $cancelReq=Get-FpsBuildCancelRequest $Job.Id $start
                if ($cancelReq) {
                    $abortReason='UserCancelled'
                    $abortNote=if ($cancelReq.Reason) { [string]$cancelReq.Reason } else { '用户在监视器主动中止本轮编译' }
                    Write-Host "[V4.2] 收到监视器中止信号（批次 $($Job.Id)），正在优雅停止本轮 UBT 子进程并释放队列锁..."
                    Stop-FpsBuildProcessTree $proc $procStartUtc
                    Clear-FpsBuildCancelRequest $Job.Id
                    break
                }
                if ($autoFailFast -and $firstErrorAt -and ($nowUtc - $firstErrorAt).TotalSeconds -ge $failFastGraceSec) {
                    $abortReason='AutoFailFast'
                    $abortNote="检测到编译报错（已收齐 $failFastGraceSec 秒上下文，共捕获 $($capturedErrors.Count) 条诊断），自动优雅中止本轮编译以立即修复"
                    Write-Host "[V4.2] 见错自动早停触发（$abortNote），正在停止剩余并行动作并释放队列锁..."
                    Stop-FpsBuildProcessTree $proc $procStartUtc
                    break
                }
            }
            if ($nowUtc -ge $nextObservation) {
                $nextObservation=$nowUtc.AddSeconds(15)
                try {
                    if (Get-Process -Name UnrealEditor,UnrealEditor-Cmd,FPSGAME -ErrorAction SilentlyContinue) {
                        foreach ($external in Get-FpsExternalUE -OwnerId $Job.Owner) {
                            $pidKey=[string]$external.ProcessId
                            if (!$externalByProcess.ContainsKey($pidKey)) {
                                $externalByProcess[$pidKey]=$external
                                Write-Warning "Outside the queue: $($external.Name)#$pidKey $($external.Script)"
                            }
                        }
                    }
                } catch {Write-Verbose "Could not sample process ancestry: $_"}
            }
            if (!$drained) {
                if ($outEof -and $errEof) { [void]$proc.WaitForExit(150) }
                else { Start-Sleep -Milliseconds 60 }
            }
        }
        for ($d=0; $d -lt 64 -and !$outEof -and $outTask.IsCompleted; $d++) {
            try { $ln=$outTask.GetAwaiter().GetResult() } catch { break }
            if ($null -eq $ln) { $outEof=$true; break }
            & $handleLine $ln
            $outTask=$proc.StandardOutput.ReadLineAsync()
        }
        for ($d=0; $d -lt 64 -and !$errEof -and $errTask.IsCompleted; $d++) {
            try { $ln=$errTask.GetAwaiter().GetResult() } catch { break }
            if ($null -eq $ln) { $errEof=$true; break }
            & $handleLine $ln
            $errTask=$proc.StandardError.ReadLineAsync()
        }
        if (!$proc.HasExited) { [void]$proc.WaitForExit(5000) }
        $code=if ($abortReason) {
            if ($abortReason -eq 'UserCancelled' -and $capturedErrors.Count -eq 0) { 130 } else { 6 }
        } else {
            [int]$proc.ExitCode
        }
    } finally {
        $nativeEnded=[DateTime]::UtcNow
        if ($proc) {
            try { if (!$proc.HasExited) { Stop-FpsBuildProcessTree $proc $start } } catch {}
            try { $proc.Dispose() } catch {}
        }
        Close-FpsBuildMeter $meter
        foreach ($keyName in $saved.Keys) {
            if ($null -eq $saved[$keyName]) {
                [Environment]::SetEnvironmentVariable($keyName,[System.Management.Automation.Language.NullString]::Value,'Process')
            } else {
                [Environment]::SetEnvironmentVariable($keyName,$saved[$keyName],'Process')
            }
        }
    }
    $info=Get-FpsBuildReport $buildLog $code
    if ($abortReason) {
        $info['AbortedEarly']=$true
        $info['AbortReason']=$abortReason
        $info['AbortNote']=$abortNote
        $info['CapturedErrorCount']=$capturedErrors.Count
        $info['CapturedErrors']=@($capturedErrors)
        if ($capturedErrors.Count -gt 0 -or $info.State -eq 'CompileError') {
            $info.State='CompileError'
            $firstSummary=if ($capturedErrors.Count -gt 0) { $capturedErrors[0] } else { [string]$info.Detail }
            $info.Detail="[提前中止:$abortReason] 已捕获 $($capturedErrors.Count) 处报错，首错: $firstSummary"
        } else {
            $info.State='UserCancelled'
            $info.Detail="[提前中止:UserCancelled] $abortNote（已完成 $($info.Completed)/$($info.Total) 动作）。"
        }
        $reasonZh=if ($abortReason -eq 'AutoFailFast') { '见错自动早停（AutoFailFast）' } else { '用户在编译监视器主动中止（UserCancelled）' }
        Write-Host '======================================================================'
        Write-Host "[V4.2 提前中止编译] 原因: $reasonZh"
        Write-Host "批次: $($Job.Id) | 已完成动作: $($info.Completed)/$($info.Total) | 已捕获报错: $($capturedErrors.Count) 处"
        if ($capturedErrors.Count -gt 0) {
            Write-Host '请优先排查并修复以下编译错误，修复完成后重新调用 Build-Editor.ps1：'
            $idx=1
            foreach ($ce in ($capturedErrors | Select-Object -First 15)) {
                Write-Host ("  {0}. {1}" -f $idx, $ce)
                $idx++
            }
        }
        Write-Host "完整日志: $buildLog"
        Write-Host '======================================================================'
    }
    $info['OutsideWindow']=@($externalByProcess.Values)
    $info['ModuleOnly']=[bool]$ModuleOnly
    $info['BuildSeconds']=[Math]::Round(($nativeEnded-$start).TotalSeconds,2)
    if ($info.BuildSeconds -gt 0) {
        $info['ActionsPerMinute']=[Math]::Round(60*$info.Completed/$info.BuildSeconds,1)
        $info['CppPerMinute']=[Math]::Round(60*$info.CppCompleted/$info.BuildSeconds,1)
    }
    if ([IO.File]::Exists($meterFile)) {$info['ResourceLog']=$meterFile}
    $info['ReusedGraphAllowed']=$reuse
    $info['InputCount']=$before.Count
    $info['GraphBefore']=$before.Graph
    $info['ReuseLookup']=$proofLookup
    $info['WarmInputsUsed']=$warmHit
    $info['PreparationSeconds']=[Math]::Round($scanTimer.Elapsed.TotalSeconds,2)
    $info['FailFast']=$effectiveStopOnError
    $info['AutoFailFast']=$autoFailFast
    $info['InputsBefore']=$before.Inputs
    # Recheck before publishing. The same proof can serve late members of the
    # current wave and very recent compatible requests. Never cache a failure.
    $proofTimer=[Diagnostics.Stopwatch]::StartNew()
    $eligible=$canShare -and !$code -and $info.ReportedSuccess -and $before.NativeDigest -and !$externalByProcess.Count
    $proofStatus=if (!$canShare) {'OptOutOrRecipeChanged'} elseif ($code) {'NativeFailure'}
        elseif (!$info.ReportedSuccess) {'NoSuccessLog'} elseif (!$before.NativeDigest) {'MissingDigest'}
        elseif ($externalByProcess.Count) {'ExternalUE'} else {'Checking'}
    $recipients=[Collections.Generic.List[string]]::new()
    if ($eligible) {
        foreach ($ticketPath in [IO.Directory]::GetFiles("$fpsV2Queue/Pending",'*.json')) {
            $otherId=[IO.Path]::GetFileNameWithoutExtension($ticketPath)
            if ($Job.Requests -contains $otherId) {continue}
            try {
                $otherTicket=[IO.File]::ReadAllText($ticketPath)|ConvertFrom-Json
                if ($otherTicket.Revision -eq '3.5' -and $otherTicket.Kind -eq 'Editor' -and
                    $otherTicket.ReuseKey -ceq $Job.ReuseKey) {$recipients.Add($otherId)}
            } catch {Write-Verbose "Recipient retired during scan: $_"}
        }
    }
    $scanAfter34=($fullEditorScan34 -and !$code)
    $after=Get-FpsBuildInputs $projectRoot -HashNative:$scanAfter34
    $info['InputsAfter']=$after.Inputs
    $info['GraphAfter']=$after.Graph
    $info['SourcesChanged']=($after.Inputs -ne $before.Inputs -or
        ($scanAfter34 -and $before.NativeDigest -and $after.NativeDigest -and $after.NativeDigest -cne $before.NativeDigest))
    if ($code -eq 0) {
        if ($eligible -and !$info.SourcesChanged) {
            try {
                if (!$after.NativeDigest) {$proofStatus='MissingDigest'}
                elseif ($before.Graph -cne $after.Graph) {$proofStatus='GraphChanged'}
                elseif ((Get-FpsV32Recipe $projectRoot $EngineRoot ([bool]$AssetMutex)) -cne $Job.ReuseKey) {
                    $proofStatus='RecipeChanged'
                } else {
                    $products=Get-FpsV32Products $projectRoot
                    if (!$products) {$proofStatus='ProductsUnavailable'}
                    elseif (@(Get-FpsV2Blocker -AllEditors:$AllEditors).Count) {$proofStatus='ExternalProcess'}
                    elseif ((Get-FpsBuildInputs $projectRoot).Inputs -cne $after.Inputs) {$info.SourcesChanged=$true}
                    else {
                        $info['Audience']=$recipients.ToArray()
                        $info['NativeDigest']=$after.NativeDigest
                        $info['Products']=$products
                        $info['ReuseKey']=$Job.ReuseKey
                        $proofStatus='Ready'
                    }
                }
            } catch {$proofStatus='EvidenceError';Write-Verbose "Build succeeded without reusable evidence: $_"}
        }
        if ($info.SourcesChanged) {
            $proofStatus='InputsChanged'
            $info.State='InputsChanged'; $info.ExitCode=76
            $info.Detail='Inputs changed during compilation. A new incremental pass is required.'
        } elseif ($before.Graph -ceq $after.Graph) {
            Write-FpsV2Record "$layoutDir/$($Job.Id).json" ([ordered]@{Graph=$after.Graph;Engine=$buildBatch;Batch=$Job.Id})
        }
    }
    $info['ProofStatus']=$proofStatus
    $info['ProofSeconds']=[Math]::Round($proofTimer.Elapsed.TotalSeconds,3)
    return $info
}

$retryOf='';$retryGraph='';$linkRetried=$false;$normalRetried=$false
$waitRemaining=$WaitMinutes*60.0
$nestedBuild=Get-FpsV3Parent
for ($pass=0; $pass -lt 3; $pass++) {
    $policy="$buildBatch|$projectFile|FPSGAMEEditor|Win64|Development|$buildFlavor|$ModuleOnly|$FullGather|$CollectAllErrors|$limit|$AssetMutex|$AllEditors|$WaitForEditor"
    if ($NoResultReuse) {$policy+='|private-'+[guid]::NewGuid().ToString('N')}
    $minutesLeft=[int][Math]::Ceiling($waitRemaining/60)
    $family=''
    if (!$nestedBuild -and !$ModuleOnly -and !$FullGather -and !$RecompileGameplay -and !$CollectAllErrors -and !$NoResultReuse -and !$linkRetried) {
        try {$family=Get-FpsV32Recipe $projectRoot $EngineRoot ([bool]$AssetMutex)}
        catch {Write-Verbose "Build sharing unavailable: $_"}
    }
    $preRead=$null
    if ($family) {
        $preRead={
            $snapshot=Get-FpsBuildInputs $projectRoot -HashNative
            [pscustomobject]@{Snapshot=$snapshot;At=[DateTime]::UtcNow}
        }
    }
    $result=Invoke-FpsV3Queue -Prepare $preRead -ReuseKey $family -Kind $buildFlavor -RetryOf $retryOf -Label "FPSGAMEEditor $ReceiptPath" -Key $policy -MaxActions $limit -MergeSeconds $MergeSeconds -WaitMinutes $minutesLeft -WaitForEditor:$WaitForEditor -AllEditors:$AllEditors -AssetMutex:$AssetMutex -Work {param($jobInfo) Invoke-FpsEditorBatch $jobInfo}
    if ($result.Reused) {Write-Host "[build] Reused successful batch $($result.ReusedFrom) via $($result.ReuseMode). No new link."}
    $waitRemaining-=[double]$result.WaitSeconds
    Write-Host "[build] batch=$($result.Batch) result=$($result.State) exit=$($result.ExitCode) log=$($result.Log)"
    if ($ReceiptPath) {
        [IO.File]::WriteAllText($ReceiptPath,($result | ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
    }
    if ($result.ExitCode -eq 0) { exit 0 }
    if ($result.Detail) {Write-Warning $result.Detail}
    # Never replay destructive recovery, retry source errors blindly or acknowledge
    # a stale result. Followers rejoin the ordinary queue after releasing all gates.
    if (!$RecompileGameplay -and !$nestedBuild -and $pass -lt 2 -and $waitRemaining -gt 0) {
        $retryOf=$result.Batch
        $retryGraph=''
        if (!$linkRetried -and (($result.State -eq 'LinkBlocked' -and $result.RetryableLink) -or $result.State -eq 'WindowChanged')) {
            $linkRetried=$true
            if ($result.State -eq 'LinkBlocked' -and !$result.SourcesChanged) {$retryGraph=$result.GraphBefore}
            Write-Host '[build] Releasing all gates and submitting one incremental recovery through the queue.'
            continue
        }
        if (!$normalRetried -and $result.State -eq 'InputsChanged') { $normalRetried=$true;continue }
        if (!$normalRetried -and $result.State -eq 'MemoryPressure' -and $result.Workers -gt 1) {
            $normalRetried=$true
            $limit=[Math]::Max(1,[int][Math]::Floor($result.Workers/2.0))
            Start-Sleep -Seconds 8
            continue
        }
    }
    throw "FPSGAMEEditor failed ($($result.State), code $($result.ExitCode)). See $($result.Log) and $fpsV2Queue/Results."
}
