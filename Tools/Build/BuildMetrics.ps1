# Capture only large builds. Never run resource queries on the UBT output thread.
# The signal and worker belong to this process; nothing is scheduled or detached.
function Start-FpsBuildMeter([string]$File) {
    $signal=$null;$runner=$null
    try {
        $signal=[Threading.ManualResetEvent]::new($false)
        $runner=[powershell]::Create()
        $reader={
            param($stop,$path)
            $ErrorActionPreference='Stop'
            $utf8=[Text.UTF8Encoding]::new($false)
            $cores=[Math]::Max(1,[Environment]::ProcessorCount)
            $errors=0
            while (!$stop.WaitOne(0)) {
                try {
                    $stat=[ordered]@{Utc=[datetime]::UtcNow.ToString('o')}
                    $cpu=Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -Filter "Name='_Total'" -OperationTimeoutSec 3
                    $stat['CpuPct']=[int]$cpu.PercentProcessorTime
                    $stat['PerformancePct']=[int]$cpu.PercentProcessorPerformance
                    $mem=Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory -OperationTimeoutSec 3
                    $stat['AvailableMB']=[long]$mem.AvailableMBytes
                    $stat['CommitFreeMB']=[long](($mem.CommitLimit-$mem.CommittedBytes)/1MB)
                    $stat['PagesOutSec']=[long]$mem.PagesOutputPersec
                    $stat['PagesInSec']=[long]$mem.PagesInputPersec
                    $counts=@{};$clCount=0
                    foreach ($proc in Get-CimInstance Win32_PerfFormattedData_PerfProc_Process -Property Name,PercentProcessorTime -OperationTimeoutSec 3) {
                        $name=$proc.Name -replace '#\d+$',''
                        if ($name -in '_Total','Idle') {continue}
                        if ($name -eq 'cl') {$clCount++}
                        $counts[$name]+=[double]$proc.PercentProcessorTime
                    }
                    $stat['Compilers']=$clCount
                    $stat['CompilerPct']=[Math]::Round([double]$counts['cl']/$cores,1)
                    $stat['LinkPct']=[Math]::Round([double]$counts['link']/$cores,1)
                    # Names only, no command lines, user data or process manipulation.
                    $stat['OtherCpu']=@($counts.GetEnumerator() | Where-Object {
                        $_.Key -notin 'cl','link','mspdbsrv','c1xx','c2' -and $_.Value -ge 2*$cores
                    } | Sort-Object Value -Descending | Select-Object -First 4 | ForEach-Object {
                        [pscustomobject]@{Name=$_.Key;Pct=[Math]::Round($_.Value/$cores,1)}
                    })
                    [IO.File]::AppendAllText($path,($stat|ConvertTo-Json -Depth 4 -Compress)+[Environment]::NewLine,$utf8)
                    $errors=0
                } catch {
                    $errors++
                    if ($errors -ge 2) {break}
                }
                if ($stop.WaitOne(20000)) {break}
            }
        }
        [void]$runner.AddScript($reader.ToString()).AddArgument($signal).AddArgument($File)
        $handle=$runner.BeginInvoke()
        return @{Stop=$signal;Engine=$runner;Handle=$handle}
    } catch {
        if ($runner) {$runner.Dispose()}
        if ($signal) {$signal.Dispose()}
        Write-Verbose "Resource samples unavailable: $_"
    }
}

function Close-FpsBuildMeter($Meter) {
    if (!$Meter) {return}
    try {
        [void]$Meter.Stop.Set()
        if (!$Meter.Handle.AsyncWaitHandle.WaitOne(250)) {$Meter.Engine.Stop()}
        [void]$Meter.Engine.EndInvoke($Meter.Handle)
    } catch {Write-Verbose "Resource sampler ended: $_"}
    finally {$Meter.Engine.Dispose();$Meter.Stop.Dispose()}
}

# On-demand only. Use UBT's event timestamps, not the last-modified time or
# the planned total. Cold start, partial progress and link time stay visible.
function Get-FpsBuildPace([string]$Log,$Result) {
    if (!$Log -or $Result.Reused) {return}
    $jsonPath=[IO.Path]::ChangeExtension($Log,'json')
    $begin=$null;$done=0;$total=0;$cpp=0;$count=0;$cppRecent=0
    $now=[datetime]::UtcNow
    $floor=$now.AddSeconds(-60)
    if ([IO.File]::Exists($jsonPath)) {
        foreach ($row in (Read-FpsBuildLog -Path $jsonPath)) {
            if ($begin -and !$row.Contains('"message":"[')) {continue}
            if ($row -notmatch '"time":"([^"]+)"') {continue}
            $stamp=[datetime]::Parse($Matches[1],[Globalization.CultureInfo]::InvariantCulture,
                [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal)
            if (!$begin) {$begin=$stamp}
            if ($row -notmatch '"message":"\[(\d+)/(\d+)\]\s+([^"]+)') {continue}
            $action=$Matches[3];$ordinal=[int]$Matches[1];$total=[int]$Matches[2]
            if ($ordinal -le $done) {continue}
            $done=$ordinal
            $isCpp=$action -match '^Compile\b.*\.cpp\b'
            if ($isCpp) {$cpp++}
            if ($stamp -gt $floor -and $stamp -le $now) {
                $count++
                if ($isCpp) {$cppRecent++}
            }
        }
    }
    $seconds=0.0
    if ($Result) {
        if ($Result.BuildSeconds -le 0) {return}
        $seconds=[double]$Result.BuildSeconds
        $done=[int]$Result.Completed;$total=[int]$Result.Total
        if ($null -ne $Result.CppCompleted) {$cpp=[int]$Result.CppCompleted}
    } elseif ($begin) {$seconds=($now-$begin).TotalSeconds}
    if ($seconds -lt 1) {return}
    $estimate=$null
    if (!$Result -and $seconds -ge 60 -and $count -ge 5 -and $total-$done -gt 5) {
        $estimate=[int][Math]::Ceiling(60*($total-$done)/$count)
    }
    return [pscustomobject]@{
        Done=$done;Total=$total;Cpp=$cpp;PerMin=[Math]::Round(60*$done/$seconds,1)
        CppPerMin=if ($begin -or $null -ne $Result.CppCompleted) {[Math]::Round(60*$cpp/$seconds,1)} else {$null}
        Last60=if (!$Result -and $seconds -ge 60) {$count} else {$null}
        CppLast60=if (!$Result -and $seconds -ge 60) {$cppRecent} else {$null}
        RemainingSeconds=$estimate
    }
}
