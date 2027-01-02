# Shared by FPSGAMEEditor and expensive foreground commandlets, on Windows PS 5.1 or pwsh.
# The queue holds data only. A live caller executes its own job; no code is read from tickets.
$fpsV2Root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$script:fpsV2CanonicalV4 = Join-Path $fpsV2Root 'Saved/BuildEditor/V4'
$fpsV2Logs = Join-Path $fpsV2Root 'Saved/BuildEditor'
$fpsV2Queue = Join-Path $fpsV2Logs 'QueueV2'
$fpsV2WindowName = 'Local\FPSGAME-NativeAndHeavy-v2'
$fpsV2QueueName = 'Local\FPSGAME-TicketIndex-v2'
. "$PSScriptRoot/BuildAdmission.ps1"

function Enter-FpsV2Mutex([Threading.Mutex]$Mutex, [int]$Milliseconds) {
    try { return $Mutex.WaitOne($Milliseconds) }
    catch [Threading.AbandonedMutexException] { return $true }
}
function Write-FpsV2Record([string]$Path, $Value) {
    # Unique destination. Never let a reader see truncated JSON.
    $temp = "$Path.$([Guid]::NewGuid().ToString('N')).tmp"
    [IO.File]::WriteAllText($temp, ($Value | ConvertTo-Json -Depth 9), [Text.UTF8Encoding]::new($false))
    [IO.File]::Move($temp, $Path)
}
function Get-FpsV2Blocker([switch]$AllEditors, [switch]$AllCompilers) {
    $query = "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='FPSGAME.exe' OR Name='FPSGAME-Win64-Shipping.exe' OR Name='FPSGAME-Win64-Development.exe' OR Name='UnrealBuildTool.exe' OR Name='dotnet.exe' OR Name='cmd.exe' OR Name='link.exe' OR Name='cl.exe'"
    foreach ($p in Get-CimInstance Win32_Process -Filter $query -ErrorAction Stop) {
        if (Test-FpsCurrentQAProcess $p) {continue}
        $cmdLine = [string]$p.CommandLine
        if ($p.Name -eq 'dotnet.exe' -and $cmdLine -and $cmdLine -notmatch 'UnrealBuildTool') { continue }
        if ($p.Name -eq 'cmd.exe' -and $cmdLine -notmatch '(?i)[\\/]Build[\\/]BatchFiles[\\/]Build\.bat(?:["\s]|$)') { continue }
        if ($p.Name -in 'cl.exe','link.exe' -and !$AllCompilers -and $cmdLine -and $cmdLine -notmatch 'FPSGAME|ColdSteelNet|UnrealEditor') { continue }
        if ($p.Name -like 'UnrealEditor*' -and !$AllEditors -and $cmdLine -and $cmdLine -notmatch 'FPSGAME\.uproject|[\\/]FPS3D[\\/]|[\\/]FPSGAMEData[\\/]|(?:^|[=" \t])FPSGAME(?:[" \t]|$)') { continue }
        $kind = if ($p.Name -eq 'UnrealEditor.exe' -or $p.Name -like 'FPSGAME*.exe') {'Interactive'} elseif ($p.Name -eq 'UnrealEditor-Cmd.exe') {'Commandlet'} else {'Build'}
        [pscustomobject]@{Kind=$kind; Name=$p.Name; ProcessId=$p.ProcessId}
    }
}
function Get-FpsV2Resources([switch]$QARender) {
    # Available includes reusable standby cache. Commit headroom is measured separately.
    $memory = Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory -ErrorAction Stop
    if (!$memory -or $memory.CommitLimit -le 0) { throw 'Windows memory counters are unavailable.' }
    [pscustomobject]@{
        Time=[DateTime]::UtcNow.ToString('o')
        AvailableMB=[long]$memory.AvailableMBytes
        CommitFreeMB=[long][Math]::Floor(([double]$memory.CommitLimit - [double]$memory.CommittedBytes)/1MB)
        PagesOutSec=[long]$memory.PagesOutputPersec
        QAPlay=Get-FpsQAPlayBudget -Render:$QARender
    }
}
function Get-FpsV2Tuning {
    # Optional user-selected speed & fail-fast profile written by Watch-BuildProgress (Saved/BuildEditor/V4/tuning.json).
    # Always fail-safe to Balanced + AutoFailFast=true if absent or unreadable; never blocks queue admission.
    $mode = 'Balanced'
    $autoFailFast = $true
    $graceSec = 4
    $path = Join-Path $script:fpsV2CanonicalV4 'tuning.json'
    if ([IO.File]::Exists($path)) {
        $fs = $null; $sr = $null
        try {
            $share = [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete
            $fs = New-Object IO.FileStream($path, [IO.FileMode]::Open, [IO.FileAccess]::Read, $share)
            $sr = New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8, $true)
            $obj = $sr.ReadToEnd() | ConvertFrom-Json
            if ($obj) {
                if ($obj.Mode -in 'Game','Balanced','Turbo') { $mode = [string]$obj.Mode }
                if ($null -ne $obj.PSObject.Properties['AutoFailFast']) { $autoFailFast = [bool]$obj.AutoFailFast }
                if ($null -ne $obj.PSObject.Properties['FailFastGraceSeconds']) {
                    $g = [int]$obj.FailFastGraceSeconds
                    if ($g -ge 1 -and $g -le 30) { $graceSec = $g }
                }
            }
        } catch {}
        finally {
            if ($sr) { $sr.Dispose() }
            if ($fs) { $fs.Dispose() }
        }
    }
    switch ($mode) {
        'Game'     { return [pscustomobject]@{ Mode='Game';     ReserveRamGB=3.5; RamPerWorkerGB=1.35; CommitPerWorkerGB=2.6; ElasticBonus=0; MaxWorkers=8;  AutoFailFast=$autoFailFast; FailFastGraceSeconds=$graceSec } }
        'Turbo'    { return [pscustomobject]@{ Mode='Turbo';    ReserveRamGB=1.5; RamPerWorkerGB=0.95; CommitPerWorkerGB=2.4; ElasticBonus=4; MaxWorkers=16; AutoFailFast=$autoFailFast; FailFastGraceSeconds=$graceSec } }
        default    { return [pscustomobject]@{ Mode='Balanced'; ReserveRamGB=2.0; RamPerWorkerGB=1.10; CommitPerWorkerGB=2.5; ElasticBonus=2; MaxWorkers=14; AutoFailFast=$autoFailFast; FailFastGraceSeconds=$graceSec } }
    }
}
function Get-FpsBuildCancelPath {
    return (Join-Path $script:fpsV2CanonicalV4 'cancel-request.json')
}
function Get-FpsBuildCancelRequest([string]$BatchId, [DateTime]$StartedUtc) {
    $path = Get-FpsBuildCancelPath
    if (![IO.File]::Exists($path)) { return $null }
    $fs = $null; $sr = $null
    try {
        $share = [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete
        $fs = New-Object IO.FileStream($path, [IO.FileMode]::Open, [IO.FileAccess]::Read, $share)
        $sr = New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8, $true)
        $obj = $sr.ReadToEnd() | ConvertFrom-Json
        if (!$obj) { return $null }
        $target = [string]$obj.Batch
        $reqUtc = [DateTime]::MinValue
        if ($obj.RequestedUtc) {
            try { $reqUtc = [DateTimeOffset]::Parse([string]$obj.RequestedUtc, [Globalization.CultureInfo]::InvariantCulture).UtcDateTime } catch {}
        }
        if ($target -and $BatchId -and $target -ceq $BatchId) { return $obj }
        if ($target -eq 'ACTIVE' -and $reqUtc -ge $StartedUtc.AddSeconds(-3)) { return $obj }
    } catch {}
    finally {
        if ($sr) { $sr.Dispose() }
        if ($fs) { $fs.Dispose() }
    }
    return $null
}
function Clear-FpsBuildCancelRequest([string]$BatchId) {
    $path = Get-FpsBuildCancelPath
    if (![IO.File]::Exists($path)) { return }
    try {
        $cur = Get-FpsBuildCancelRequest $BatchId ([DateTime]::UtcNow.AddHours(-1))
        if ($cur -or [string]::IsNullOrWhiteSpace($BatchId)) {
            [IO.File]::Delete($path)
        }
    } catch {}
}
function Get-FpsV2Workers($Samples, [int]$Ceiling) {
    $ram = [double]($Samples | Measure-Object AvailableMB -Minimum).Minimum / 1024
    $commit = [double]($Samples | Measure-Object CommitFreeMB -Minimum).Minimum / 1024
    $tuning = Get-FpsV2Tuning
    # Nonzero -MaxParallelActions bypasses UBT's initial GC estimate. Keep UBA's runtime WaitOnMem guard.
    # Calibrated to real FPSGAME cl.exe footprint (~0.6-0.95 GB WS, ~2.5 GB commit) without the 8-12 GB cliff.
    $ramBudget = if ($ram -lt 4.5) { 0 } else { [int][Math]::Floor(($ram - $tuning.ReserveRamGB) / $tuning.RamPerWorkerGB) }
    $commitBudget = [int][Math]::Floor(($commit - 4.0) / $tuning.CommitPerWorkerGB)
    $base = [Math]::Min($ramBudget, $commitBudget)
    # When ample RAM/commit and low paging, grant small elastic headroom so UBA WaitOnMem can scale up mid-build if RAM frees up.
    $heavyPaging = (@($Samples | Where-Object { $_.PagesOutSec -ge 1024 }).Count -ge 2)
    $lowPaging = (@($Samples | Where-Object { $_.PagesOutSec -ge 512 }).Count -eq 0)
    $elastic = if ($base -ge 2 -and $ram -ge 8.0 -and $commit -ge 16.0 -and $lowPaging) { [int]$tuning.ElasticBonus } else { 0 }
    $limit = if ($base -le 0) { 0 } else { [Math]::Min($base + $elastic, [Math]::Min($commitBudget, [Math]::Min([int]$tuning.MaxWorkers, [Environment]::ProcessorCount))) }
    if ($heavyPaging) { $limit = [Math]::Min($limit, 2) }
    foreach ($sample in $Samples) {
        if ($sample.PSObject.Properties['QAPlay'] -and $sample.QAPlay) {
            $limit=[Math]::Min($limit,[int]$sample.QAPlay.MaxActions)
        }
    }
    return [Math]::Max(0, [Math]::Min($limit, $Ceiling))
}
# A small private transformation must not run a second large UE process or
# wait for resources while holding a queue window. No queue state is touched.
function Wait-FpsOfflineHeadroom {
    if (Get-FpsV3Parent) {return}
    $until=[datetime]::UtcNow.AddMinutes(120)
    do {
        $available=Get-FpsV2Resources
        if ($available.AvailableMB -ge 4096 -and $available.CommitFreeMB -ge 6144 -and $available.PagesOutSec -lt 1024) {return}
        Start-Sleep -Seconds 10
    } while ([datetime]::UtcNow -lt $until)
    throw 'Offline step deferred for low memory. No UE lease was held.'
}
# Pending records are immutable and ticket IDs never repeat. Retain only live
# records in this caller, not a new shared process or a second queue.
$script:fpsPendingCache32=@{}
function Get-FpsV2Pending {
    # Caller holds the short ticket index mutex. DeleteOnClose leases survive PID reuse
    # and disappear on cancellation or process death. Retire only the scheduler's records.
    $names=[IO.Directory]::GetFiles("$fpsV2Queue/Pending",'*.json')
    [Array]::Sort($names,[StringComparer]::Ordinal)
    $liveCache=@{}
    foreach ($path in $names) {
        $id=[IO.Path]::GetFileNameWithoutExtension($path)
        if ($id -notmatch '^\d{19}-[a-f0-9]{32}$') {throw 'Invalid ticket file name.'}
        if (![IO.File]::Exists("$fpsV2Queue/Leases/$id.live") -or [IO.File]::Exists("$fpsV2Queue/Results/$id.json")) {
            if (![IO.File]::Exists("$fpsV2Queue/Results/$id.json")) {
                Write-FpsV2Record "$fpsV2Queue/Results/$id.json" ([ordered]@{Id=$id; State='Abandoned'; ExitCode=125; EndedUtc=[DateTime]::UtcNow.ToString('o')})
            }
            [IO.File]::Move($path, "$fpsV2Queue/History/$id.json")
            continue
        }
        $item=$script:fpsPendingCache32[$id]
        if (!$item) {$item=[IO.File]::ReadAllText($path) | ConvertFrom-Json}
        $liveCache[$id]=$item
        if ($item.Id -ne $id) { throw 'Invalid build ticket identity.' }
        $item
    }
    $script:fpsPendingCache32=$liveCache
}
# Keep the original ticket directory, locks and public name during a live upgrade.
. "$PSScriptRoot/QueueV3.ps1"

function Invoke-FpsV2Queue {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Kind,
        [Parameter(Mandatory)][string]$Key,
        [Parameter(Mandatory)][scriptblock]$Work,
        [int]$MergeSeconds=3, [int]$MaxActions=16, [int]$WaitMinutes=120,
        [int]$RequiredMB=5120, [switch]$WaitForEditor, [switch]$AllEditors,
        [switch]$AssetMutex, [string]$Label
    )
    Invoke-FpsV3Queue @PSBoundParameters
}
