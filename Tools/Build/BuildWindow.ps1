# Shared by FPSGAMEEditor and expensive foreground commandlets, on Windows PS 5.1 or pwsh.
# The queue holds data only. A live caller executes its own job; no code is read from tickets.
$fpsV2Root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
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
function Get-FpsV2Workers($Samples, [int]$Ceiling) {
    $ram = [double]($Samples | Measure-Object AvailableMB -Minimum).Minimum / 1024
    $commit = [double]($Samples | Measure-Object CommitFreeMB -Minimum).Minimum / 1024
    # Nonzero -MaxParallelActions bypasses UBT's initial GC estimate. Keep UBA's runtime guard.
    $tier = if ($ram -ge 24) {16} elseif ($ram -ge 20) {12} elseif ($ram -ge 16) {10} elseif ($ram -ge 12) {8} elseif ($ram -ge 8) {4} elseif ($ram -ge 5) {2} else {0}
    $budget = [int][Math]::Floor([Math]::Min($ram-1.5, $commit-4.0) / 1.5)
    $limit = [Math]::Min([int]$tier, [Math]::Min($budget, [Environment]::ProcessorCount))
    if (@($Samples | Where-Object { $_.PagesOutSec -ge 1024 }).Count -ge 2) { $limit = [Math]::Min($limit, 2) }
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
