# FPSGAME 实时编译进度监视器 V1（纯只读 WPF 界面，零锁定日志、零干扰 UBT/UE/V4.2）
# 覆盖全链路：V4.2 排队/私有源快照 -> UHT 反射 -> C++ 并行编译 -> 链接 DLL -> V4.2 布局/对象核验 -> 双槽原子发布
# 用法：双击同目录 Watch-BuildProgress.cmd，或运行：
#   powershell -NoProfile -STA -ExecutionPolicy Bypass -File Tools\Build\Watch-BuildProgress.ps1
# 无头校验模式：追加 -Snapshot

param(
    [string]$ProjectRoot = '',
    [int]$RefreshMs = 1500,
    [int]$RecentCount = 10,
    [switch]$Snapshot
)

$ErrorActionPreference = 'SilentlyContinue'
if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
}

$script:QueueDir       = Join-Path $ProjectRoot 'Saved\BuildEditor\QueueV2'
$script:PendingDir     = Join-Path $script:QueueDir 'Pending'
$script:LeasesDir      = Join-Path $script:QueueDir 'Leases'
$script:BatchesDir     = Join-Path $script:QueueDir 'Batches'
$script:ResultsDir     = Join-Path $script:QueueDir 'Results'
$script:WaitDir        = Join-Path $script:QueueDir 'Wait'
$script:V4Dir          = Join-Path $ProjectRoot 'Saved\BuildEditor\V4'
$script:ReleasePath    = Join-Path $ProjectRoot 'Saved\BuildEditor\IntegrityV36\release.json'
$script:PublishedPath  = Join-Path $script:V4Dir 'published.json'
$script:TuningPath     = Join-Path $script:V4Dir 'tuning.json'
$script:CancelReqPath  = Join-Path $script:V4Dir 'cancel-request.json'
$script:DevBuildDir    = Join-Path $ProjectRoot 'Work\V4\Dev\Saved\BuildEditor'
$script:SuppressUiEv   = $false
$script:LegacyBuildDir = Join-Path $ProjectRoot 'Saved\BuildEditor'
$script:FormalDllPath  = Join-Path $ProjectRoot 'Binaries\Win64\UnrealEditor-FPSGAME.dll'
$script:SelfPid        = $PID

# --- 纯 .NET 零编译系统内存读取（无需调用 csc.exe，毫秒级冷启动） ---
Add-Type -AssemblyName Microsoft.VisualBasic -ErrorAction SilentlyContinue
$script:ComputerInfo   = New-Object Microsoft.VisualBasic.Devices.ComputerInfo
$script:LastCommitScan = [datetime]::MinValue

# --- 状态缓存（按字节偏移增量读取编译日志，绝不锁文件、绝不卡 UI） ---
$script:State = [ordered]@{
    PrimaryLogPath        = ''
    PrimaryLogCreatedUtc  = [datetime]::MinValue
    PrimaryOffset         = [int64]0
    PrimaryLineBuf        = ''
    TrackedBatchId        = ''
    LastLogWrite          = $null

    RunKind               = 'IDLE'  # IDLE | QUEUE_WAIT | PREPARE | UHT | COMPILE | LINK | VERIFY | PUBLISH | OTHER_TASK | SUCCEEDED | UP_TO_DATE | REUSED | FAILED | DRIFT
    IsActive              = $false
    TargetName            = 'FPSGAMEEditor'
    BadgeText             = ''
    ModeLabel             = '检测中'
    CurrentActivity       = '等待检测 V4.2 编译队列...'

    StageQueue            = 'Pending'
    StageUht              = 'Pending'
    StageCompile          = 'Pending'
    StageLink             = 'Pending'
    StageVerify           = 'Pending'
    StagePublish          = 'Pending'

    DoneActions           = 0
    TotalActions          = 0
    CppDone               = 0
    LinkActions           = 0
    WarningCount          = 0
    ErrorCount            = 0
    IsUpToDate            = $false
    IsLinking             = $false
    LinkFallbackWarn      = $false
    UbtResult             = ''      # '' | Succeeded | Failed
    UbtTotalSec           = 0.0
    ForcedUht             = $false

    BatchWorkers          = 0
    BatchMergedCount      = 0
    BatchAdmission        = ''
    BatchLabel            = ''
    BatchStartTime        = $null
    ActionStartTime       = $null
    WaitElapsedSec        = 0.0
    WaitReason            = ''

    # 系统与进程资源
    AvailRamGB            = 0.0
    TotalRamGB            = 0.0
    AvailCommitGB         = 0.0
    ToolchainMemGB        = 0.0
    CompilerCount         = 0
    LinkerCount           = 0
    UhtCount              = 0
    UbtPid                = 0
    EditorCount           = 0
    CmdCount              = 0
    ResCpuPct             = -1
    ResCompilerPct        = -1.0
    ResLinkPct            = -1.0

    # 正式放行门禁与 DLL 状态
    ReleaseStatus         = 'unknown'
    ReleaseBatch          = ''
    ActiveSlot            = ''
    DllExists             = $false
    DllWriteTime          = $null
    DllSizeMiB            = 0.0

    # V4.2 调速档位、见错早停与主动中止状态
    TuningMode            = 'Balanced'   # Game | Balanced | Turbo
    AutoFailFast          = $true
    FailFastGraceSeconds  = 4
    CancelPending         = $false
    CancelPendingBatch    = ''
    EstNextWorkers        = 0
    TunedClCount          = 0
    TuningHint            = ''

    # 最新完成结果摘要（空闲态或对照）
    LatestResult          = $null
    RunningBatches        = New-Object System.Collections.Generic.List[object]
    QueuedTickets         = New-Object System.Collections.Generic.List[object]
    RecentReceipts        = New-Object System.Collections.Generic.List[object]

    ErrorLines            = New-Object System.Collections.Generic.List[string]
    ErrorDedup            = [ordered]@{}
    TailLines             = New-Object System.Collections.Generic.List[string]
    SpeedSamples          = New-Object System.Collections.Generic.List[object]
}

function Reset-LogMetrics {
    $script:State.PrimaryOffset    = [int64]0
    $script:State.PrimaryLineBuf   = ''
    $script:State.DoneActions      = 0
    $script:State.TotalActions     = 0
    $script:State.CppDone          = 0
    $script:State.LinkActions      = 0
    $script:State.WarningCount     = 0
    $script:State.ErrorCount       = 0
    $script:State.IsUpToDate       = $false
    $script:State.IsLinking        = $false
    $script:State.LinkFallbackWarn = $false
    $script:State.UbtResult        = ''
    $script:State.UbtTotalSec      = 0.0
    $script:State.ForcedUht        = $false
    $script:State.ActionStartTime  = $null
    $script:State.ErrorLines.Clear()
    $script:State.ErrorDedup       = [ordered]@{}
    $script:State.TailLines.Clear()
    $script:State.SpeedSamples.Clear()
}

# --- 共享只读 UTF-8 读取（零独占锁，永不阻塞 V4.2 / UBT） ---
function Read-SharedText([string]$Path) {
    if (-not $Path -or -not [IO.File]::Exists($Path)) { return '' }
    $fs = $null; $sr = $null
    try {
        $share = [System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete
        $fs = New-Object System.IO.FileStream($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, $share)
        $sr = New-Object System.IO.StreamReader($fs, [System.Text.Encoding]::UTF8, $true)
        return $sr.ReadToEnd()
    } catch { return '' }
    finally {
        if ($sr) { $sr.Dispose() }
        if ($fs) { $fs.Dispose() }
    }
}

function Read-SharedJson([string]$Path) {
    $raw = Read-SharedText $Path
    if ([string]::IsNullOrWhiteSpace($raw)) { return $null }
    try { return ($raw | ConvertFrom-Json) }
    catch { return $null }
}

function Parse-UtcToLocal([string]$Iso) {
    if ([string]::IsNullOrWhiteSpace($Iso)) { return $null }
    try {
        $dto = [DateTimeOffset]::Parse($Iso, [Globalization.CultureInfo]::InvariantCulture)
        return $dto.ToLocalTime().DateTime
    } catch { return $null }
}

function Format-Duration([double]$Seconds) {
    if ($Seconds -lt 0) { $Seconds = 0 }
    $ts = [TimeSpan]::FromSeconds([Math]::Floor($Seconds))
    if ($ts.TotalHours -ge 1) {
        return ('{0:00}:{1:00}:{2:00}' -f [int][Math]::Floor($ts.TotalHours), $ts.Minutes, $ts.Seconds)
    }
    return ('{0:00}:{1:00}' -f $ts.Minutes, $ts.Seconds)
}

function Short-BatchId([string]$Id) {
    if ([string]::IsNullOrWhiteSpace($Id)) { return '--' }
    if ($Id -match '-([a-fA-F0-9]{8,})$') { return $Matches[1].Substring(0, 8) }
    if ($Id.Length -gt 12) { return $Id.Substring($Id.Length - 8) }
    return $Id
}

function Short-SourcePath([string]$Text) {
    if ([string]::IsNullOrWhiteSpace($Text)) { return '' }
    $s = $Text -replace '(?i)[A-Z]:\\FPS3D\\FPSGAME\\Work\\V4\\Dev\\', ''
    $s = $s -replace '(?i)[A-Z]:\\FPS3D\\FPSGAME\\', ''
    return $s
}

function Short-WaitReason([string]$Reason) {
    if ([string]::IsNullOrWhiteSpace($Reason)) { return '等待执行窗口' }
    return ([regex]::Replace($Reason, '\b\d{19}-([a-fA-F0-9]{8})[a-fA-F0-9]{24}\b', '#$1'))
}

# --- 仅用于界面显示的可逆 MSVC CP936 诊断字节还原（不改动任何磁盘日志） ---
function Recover-Msvc936Line([string]$Line) {
    if ([string]::IsNullOrEmpty($Line)) { return $Line }
    if ($Line -notmatch '[\uFF80-\uFFFF]{2}') { return $Line }
    if ($Line -notmatch '(?i)\b(?:C|LNK|MSB)\d{4}\b|UnrealEditor-.+\.(?:lib|exp|ilk|dll)\b|error|warning') { return $Line }
    try {
        $enc = [Text.Encoding]::GetEncoding(936, [Text.EncoderFallback]::ExceptionFallback, [Text.DecoderFallback]::ExceptionFallback)
        $eval = [Text.RegularExpressions.MatchEvaluator]{
            param($m)
            try {
                $bytes = New-Object byte[] $m.Length
                for ($i = 0; $i -lt $bytes.Length; $i++) {
                    $bytes[$i] = [byte]([int]$m.Value[$i] -band 255)
                }
                $dec = $enc.GetString($bytes)
                if ($dec -match '[\u3400-\u9fff\u3000-\u303f\u2010-\u2030\uff00-\uff5e]' -and
                    [Convert]::ToBase64String($enc.GetBytes($dec)) -ceq [Convert]::ToBase64String($bytes)) {
                    return $dec
                }
            } catch {}
            return $m.Value
        }
        return [regex]::Replace($Line, '[\uFF80-\uFFFF]{2,}', $eval)
    } catch { return $Line }
}

function Read-AppendedLines {
    param(
        [string]$Path,
        [ref]$Offset,
        [ref]$LineBuf,
        [int]$MaxBytes = 33554432
    )
    $outLines = New-Object System.Collections.Generic.List[string]
    if (-not $Path -or -not [IO.File]::Exists($Path)) { return $outLines }
    $fs = $null
    try {
        $share = [System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete
        $fs = New-Object System.IO.FileStream($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, $share)
        $len = $fs.Length
        if ($len -lt $Offset.Value) {
            $Offset.Value = [int64]0
            $LineBuf.Value = ''
        }
        if ($len -eq $Offset.Value) { return $outLines }
        $remaining = [int64][Math]::Min(($len - $Offset.Value), [int64]$MaxBytes)
        [void]$fs.Seek($Offset.Value, [System.IO.SeekOrigin]::Begin)
        $sb = New-Object System.Text.StringBuilder
        if ($LineBuf.Value) { [void]$sb.Append($LineBuf.Value) }
        $chunkSize = 1048576
        $buf = New-Object byte[] $chunkSize
        while ($remaining -gt 0) {
            $want = [int][Math]::Min($remaining, [int64]$chunkSize)
            $read = $fs.Read($buf, 0, $want)
            if ($read -le 0) { break }
            $Offset.Value = $Offset.Value + $read
            $remaining -= $read
            [void]$sb.Append([System.Text.Encoding]::UTF8.GetString($buf, 0, $read))
        }
        $text = $sb.ToString()
        $parts = $text -split "`r?`n"
        if ($parts.Length -gt 1) {
            for ($i = 0; $i -lt ($parts.Length - 1); $i++) {
                $outLines.Add($parts[$i])
            }
            $LineBuf.Value = $parts[$parts.Length - 1]
        } else {
            $LineBuf.Value = $text
        }
    } catch {
    } finally {
        if ($fs) { $fs.Dispose() }
    }
    return $outLines
}

function Add-TailLine([string]$Line) {
    if ([string]::IsNullOrWhiteSpace($Line)) { return }
    $clean = (Recover-Msvc936Line $Line).Trim()
    if ($clean.Length -gt 240) { $clean = $clean.Substring(0, 240) + '...' }
    $script:State.TailLines.Add($clean)
    while ($script:State.TailLines.Count -gt 50) {
        $script:State.TailLines.RemoveAt(0)
    }
}

function Add-ErrorLine([string]$Line) {
    if ([string]::IsNullOrWhiteSpace($Line)) { return }
    $clean = Short-SourcePath ((Recover-Msvc936Line $Line).Trim())
    if ($clean.Length -gt 260) { $clean = $clean.Substring(0, 257) + '...' }
    if (-not $script:State.ErrorDedup.Contains($clean)) {
        $script:State.ErrorDedup[$clean] = $true
        $script:State.ErrorLines.Add($clean)
        while ($script:State.ErrorLines.Count -gt 40) {
            $script:State.ErrorLines.RemoveAt(0)
        }
    }
}

function Resolve-BatchLogPath([string]$BatchId, [string]$HintLog = '') {
    if ($HintLog -and [IO.File]::Exists($HintLog)) { return $HintLog }
    if (-not $BatchId) { return '' }
    $devLog = Join-Path $script:DevBuildDir ("build-$BatchId.log")
    if ([IO.File]::Exists($devLog)) { return $devLog }
    $legLog = Join-Path $script:LegacyBuildDir ("build-$BatchId.log")
    if ([IO.File]::Exists($legLog)) { return $legLog }
    return ''
}

function Parse-BuildLogLine([string]$RawLine) {
    if ([string]::IsNullOrWhiteSpace($RawLine)) { return }
    $line = Recover-Msvc936Line $RawLine

    if ($line -match 'Parsing headers for\s+(\S+)|Running UnrealHeaderTool|UHTManifest|Generating code for') {
        if ($Matches[1]) { $script:State.TargetName = $Matches[1] }
        if ($script:State.StageUht -ne 'Done') {
            $script:State.StageQueue = 'Done'
            $script:State.StageUht   = 'Active'
            $script:State.CurrentActivity = 'UHT 反射代码解析与生成中...'
        }
    } elseif ($line -match 'Total of (\d+) written') {
        $script:State.StageQueue = 'Done'
        $script:State.StageUht   = 'Done'
        if ([int]$Matches[1] -gt 0) { $script:State.ForcedUht = $true }
    } elseif ($line -match 'Using Unreal Build Accelerator local executor to run (\d+) action\(s\)|Building (\d+) actions with') {
        $tot = if ($Matches[1]) { [int]$Matches[1] } else { [int]$Matches[2] }
        if ($tot -gt 0) {
            $script:State.TotalActions = $tot
            $script:State.StageQueue   = 'Done'
            $script:State.StageUht     = 'Done'
            if ($script:State.StageCompile -ne 'Done') { $script:State.StageCompile = 'Active' }
            if (-not $script:State.ActionStartTime) { $script:State.ActionStartTime = Get-Date }
            $script:State.CurrentActivity = "UBA 本地执行器启动：共 $tot 个构建动作"
        }
    } elseif ($line -match 'Target is up to date') {
        $script:State.IsUpToDate   = $true
        $script:State.StageQueue   = 'Done'
        $script:State.StageUht     = 'Done'
        $script:State.StageCompile = 'Done'
        $script:State.StageLink    = 'Skipped'
        $script:State.CurrentActivity = 'Target is up to date（零动作 · 源码与目标一致）'
    } elseif ($line -match '^\[(\d+)/(\d+)\]\s+(Compile|Link|WriteMetadata|Resource|Action)\b(.*)$') {
        $done = [int]$Matches[1]
        $tot  = [int]$Matches[2]
        $verb = $Matches[3]
        $rest = $Matches[4].Trim() -replace '\s+\[NoUba\]\s*$', ''
        if ($tot -gt 0) {
            if ($done -ge $script:State.DoneActions -or $script:State.TotalActions -ne $tot) {
                $script:State.DoneActions  = $done
                $script:State.TotalActions = $tot
            }
            if (-not $script:State.ActionStartTime) { $script:State.ActionStartTime = Get-Date }
            $script:State.StageQueue = 'Done'
            $script:State.StageUht   = 'Done'
            if ($verb -eq 'Compile') {
                $script:State.CppDone++
                $script:State.IsLinking    = $false
                $script:State.StageCompile = 'Active'
                if ($script:State.StageLink -eq 'Active') { $script:State.StageLink = 'Pending' }
                $script:State.CurrentActivity = "[$done/$tot] 编译 $rest"
            } elseif ($verb -eq 'Link') {
                $script:State.LinkActions++
                $script:State.IsLinking = $true
                if ($rest -match 'UnrealEditor-FPSGAME\.(?:lib|dll)|FPSGAME\.exe') {
                    $script:State.StageCompile = 'Done'
                    if ($script:State.StageLink -ne 'Done') { $script:State.StageLink = 'Active' }
                } elseif ($script:State.StageCompile -eq 'Pending') {
                    $script:State.StageCompile = 'Active'
                }
                $script:State.CurrentActivity = "[$done/$tot] 链接 $rest"
            } elseif ($verb -eq 'WriteMetadata') {
                $script:State.StageCompile = 'Done'
                $script:State.StageLink    = 'Done'
                $script:State.CurrentActivity = "[$done/$tot] 写入目标元数据 $rest"
            } else {
                $script:State.CurrentActivity = "[$done/$tot] $verb $rest"
            }
        }
    } elseif ($line -match 'warning LNK4076') {
        $script:State.LinkFallbackWarn = $true
        $script:State.WarningCount++
    } elseif ($line -match ':\s*warning (?:C|LNK|MSB)\d+\s*:') {
        $script:State.WarningCount++
    } elseif ($line -match ':\s*(?:fatal\s+)?error (?:C|LNK|MSB|UBT|CS)\d+\s*:|\(\d+(?:,\d+)?\)\s*:\s*Error:\s+|Unhandled exception:|Unable to build while Live Coding') {
        $script:State.ErrorCount++
        Add-ErrorLine $line
    } elseif ($line -match '^\s*Result:\s*Succeeded\b') {
        $script:State.UbtResult = 'Succeeded'
        $script:State.StageQueue = 'Done'
        $script:State.StageUht   = 'Done'
        if ($script:State.IsUpToDate) {
            $script:State.StageCompile = 'Done'
            $script:State.StageLink    = 'Skipped'
        } else {
            $script:State.StageCompile = 'Done'
            if ($script:State.StageLink -eq 'Active' -or $script:State.LinkActions -gt 0) {
                $script:State.StageLink = 'Done'
            } else {
                $script:State.StageLink = 'Skipped'
            }
        }
    } elseif ($line -match '^\s*Result:\s*Failed\b(.*)$') {
        $script:State.UbtResult = 'Failed'
        if ($script:State.ErrorCount -eq 0) {
            $script:State.ErrorCount = 1
            Add-ErrorLine $line
        }
        if ($script:State.StageLink -eq 'Active') {
            $script:State.StageLink = 'Failed'
        } elseif ($script:State.StageUht -eq 'Active') {
            $script:State.StageUht = 'Failed'
        } else {
            $script:State.StageCompile = 'Failed'
        }
    } elseif ($line -match 'Total execution time:\s*([\d\.]+)\s*seconds') {
        $script:State.UbtTotalSec = [double]$Matches[1]
    }
}

function Get-ReceiptDeliveryTag($Rec) {
    if (-not $Rec) { return '未知' }
    $st = [string]$Rec.State
    if ($st -eq 'Succeeded') {
        if ($Rec.Reused -eq $true) {
            $rm = if ($Rec.ReuseMode) { [string]$Rec.ReuseMode } else { '复用' }
            return "命中复用($rm)"
        }
        $isMergedFollower = ($Rec.Batch -and $Rec.Id -and ($Rec.Id -ne $Rec.Batch))
        $slot = if ($Rec.PublishedSlot) { [string]$Rec.PublishedSlot } else { '' }
        if ($Rec.Kind -ne 'Editor') {
            return '执行成功'
        }
        if ($Rec.LinkedModule -eq $true) {
            $la = if ($Rec.LinkActual) { [string]$Rec.LinkActual } else { 'Linked' }
            $prefix = if ($isMergedFollower) { '合批·实链' } else { '实链发布' }
            if ($slot) { return "$prefix($slot/$la)" }
            return "$prefix($la)"
        }
        if ($Rec.LinkActual -eq 'NoMainLink' -or ([int]$Rec.Total -eq 0 -and [int]$Rec.CppCompleted -eq 0)) {
            $prefix = if ($isMergedFollower) { '合批·零动作' } else { '零动作·核验' }
            if ($slot) { return "$prefix($slot)" }
            return $prefix
        }
        if ($slot) { return "发布成功($slot)" }
        return '构建成功'
    }
    if ($Rec.AbortedEarly -eq $true) {
        if ($Rec.AbortReason -eq 'AutoFailFast') { return '见错早停' }
        if ($st -eq 'CompileError') { return '主动中止(含错)' }
        return '已主动中止'
    }
    switch ($st) {
        'CompileError'       { return ("编译失败(Exit {0})" -f $Rec.ExitCode) }
        'UserCancelled'      { return '已主动中止' }
        'InputsChanged'      { return '输入漂移(待续接)' }
        'PublicationBlocked' { return '发布受阻' }
        'TimedOut'           { return '排队超时' }
        'Abandoned'          { return '已取消' }
        'CapacityDenied'     { return '资源不足拒绝' }
        default              { if ($st) { return $st } else { "Exit $($Rec.ExitCode)" } }
    }
}

function Update-ProcessAndMemoryMetrics {
    # 1. 系统内存（纯 .NET ComputerInfo 实时物理内存 + 3s 节流 Commit 余量，零 csc.exe 编译开销）
    try {
        if ($script:ComputerInfo) {
            $script:State.AvailRamGB = [Math]::Round($script:ComputerInfo.AvailablePhysicalMemory / 1GB, 2)
            $script:State.TotalRamGB = [Math]::Round($script:ComputerInfo.TotalPhysicalMemory / 1GB, 1)
        }
        $nowMem = Get-Date
        if ($script:State.AvailCommitGB -le 0.0 -or ($nowMem - $script:LastCommitScan).TotalSeconds -ge 3.0) {
            $script:LastCommitScan = $nowMem
            $os = Get-CimInstance -ClassName Win32_OperatingSystem -Property FreeVirtualMemory -ErrorAction Ignore
            if ($os -and $os.FreeVirtualMemory) {
                $script:State.AvailCommitGB = [Math]::Round($os.FreeVirtualMemory / 1MB, 2)
            }
        }
    } catch {}

    # 2. 活跃编译/UE 进程统计（Ignore 避免未运行进程写入 $Error）
    $clCnt = 0; $lnkCnt = 0; $uhtCnt = 0; $ubtPid = 0; $edCnt = 0; $cmdCnt = 0
    $toolBytes = [int64]0
    try {
        $procs = Get-Process -Name UnrealBuildTool, cl, link, lld-link, UnrealHeaderTool, UbaAgent, mspdbsrv, UnrealEditor, UnrealEditor-Cmd -ErrorAction Ignore
        foreach ($p in $procs) {
            $pn = $p.ProcessName
            switch -Wildcard ($pn) {
                'UnrealBuildTool'  { $ubtPid = $p.Id; $toolBytes += $p.WorkingSet64 }
                'cl'               { $clCnt++; $toolBytes += $p.WorkingSet64 }
                'link'             { $lnkCnt++; $toolBytes += $p.WorkingSet64 }
                'lld-link'         { $lnkCnt++; $toolBytes += $p.WorkingSet64 }
                'UnrealHeaderTool' { $uhtCnt++; $toolBytes += $p.WorkingSet64 }
                'UbaAgent'         { $toolBytes += $p.WorkingSet64 }
                'mspdbsrv'         { $toolBytes += $p.WorkingSet64 }
                'UnrealEditor'     { $edCnt++ }
                'UnrealEditor-Cmd' { $cmdCnt++ }
            }
        }
    } catch {}

    $script:State.CompilerCount  = $clCnt
    $script:State.LinkerCount    = $lnkCnt
    $script:State.UhtCount       = $uhtCnt
    $script:State.UbtPid         = $ubtPid
    $script:State.EditorCount    = $edCnt
    $script:State.CmdCount       = $cmdCnt
    $script:State.ToolchainMemGB = [Math]::Round($toolBytes / 1GB, 2)
}

function Update-ReleaseGateInfo {
    $rel = Read-SharedJson $script:ReleasePath
    if ($rel) {
        $script:State.ReleaseStatus = [string]$rel.status
        $script:State.ReleaseBatch  = [string]$rel.batch
    } else {
        $script:State.ReleaseStatus = 'missing'
        $script:State.ReleaseBatch  = ''
    }

    $pub = Read-SharedJson $script:PublishedPath
    if ($pub -and $pub.new -and $pub.new.slot) {
        $script:State.ActiveSlot = [string]$pub.new.slot
    } else {
        $script:State.ActiveSlot = ''
    }

    if ([IO.File]::Exists($script:FormalDllPath)) {
        try {
            $fi = New-Object System.IO.FileInfo($script:FormalDllPath)
            $script:State.DllExists    = $true
            $script:State.DllWriteTime = $fi.LastWriteTime
            $script:State.DllSizeMiB   = [Math]::Round($fi.Length / 1MB, 1)
        } catch {
            $script:State.DllExists = $false
        }
    } else {
        $script:State.DllExists = $false
    }
}

function Update-ResourceSample([string]$BatchId) {
    $script:State.ResCpuPct      = -1
    $script:State.ResCompilerPct = -1.0
    $script:State.ResLinkPct     = -1.0
    if (-not $BatchId) { return }
    $rp = Join-Path $script:DevBuildDir ("build-$BatchId.resources.jsonl")
    if (-not [IO.File]::Exists($rp)) { return }
    $raw = Read-SharedText $rp
    if ([string]::IsNullOrWhiteSpace($raw)) { return }
    $lines = $raw -split "`r?`n"
    for ($i = $lines.Length - 1; $i -ge 0; $i--) {
        $ln = $lines[$i].Trim()
        if ($ln.StartsWith('{')) {
            try {
                $obj = $ln | ConvertFrom-Json
                if ($null -ne $obj.CpuPct)      { $script:State.ResCpuPct      = [int]$obj.CpuPct }
                if ($null -ne $obj.CompilerPct) { $script:State.ResCompilerPct = [double]$obj.CompilerPct }
                if ($null -ne $obj.LinkPct)     { $script:State.ResLinkPct     = [double]$obj.LinkPct }
            } catch {}
            break
        }
    }
}

function Update-BuildState {
    $now = Get-Date
    Update-ProcessAndMemoryMetrics
    Update-ReleaseGateInfo

    # 1. 扫描实时 Pending + Leases（只用 File.Exists 探测 .live，绝不打开 .live 文件）
    $livePendingMap = [ordered]@{}
    $livePendingList = New-Object System.Collections.Generic.List[object]
    if ([IO.Directory]::Exists($script:PendingDir)) {
        $pFiles = Get-ChildItem -LiteralPath $script:PendingDir -Filter '*.json' -File -ErrorAction SilentlyContinue | Sort-Object Name
        foreach ($pf in $pFiles) {
            $id = $pf.BaseName
            $leasePath  = Join-Path $script:LeasesDir  ("$id.live")
            $resultPath = Join-Path $script:ResultsDir ("$id.json")
            if ([IO.File]::Exists($leasePath) -and (-not [IO.File]::Exists($resultPath))) {
                $obj = Read-SharedJson $pf.FullName
                if ($obj) {
                    $subLocal = Parse-UtcToLocal ([string]$obj.SubmittedUtc)
                    $waitSec  = if ($subLocal) { [Math]::Max(0.0, ($now - $subLocal).TotalSeconds) } else { 0.0 }
                    $waitReason = ''
                    $wp = Join-Path $script:WaitDir ("$id.json")
                    if ([IO.File]::Exists($wp)) {
                        $wo = Read-SharedJson $wp
                        if ($wo -and $wo.Reason) { $waitReason = [string]$wo.Reason }
                    }
                    $item = [pscustomobject]@{
                        Id           = $id
                        Kind         = if ($obj.Kind) { [string]$obj.Kind } else { 'Task' }
                        Label        = if ($obj.Label) { [string]$obj.Label } else { '' }
                        Submitted    = $subLocal
                        WaitSeconds  = $waitSec
                        WaitReason   = $waitReason
                        DevLane      = [bool]$obj.DevLane
                        UseStable    = [bool]$obj.UseStable
                        CanOverlap   = [bool]$obj.CanOverlap
                        ClientPid    = $obj.Client
                    }
                    $livePendingMap[$id] = $item
                    $livePendingList.Add($item)
                }
            }
        }
    }

    # 2. 识别当前运行中的 Batches
    $script:State.RunningBatches.Clear()
    $inRunningSet = @{}
    if ([IO.Directory]::Exists($script:BatchesDir)) {
        $bFiles = Get-ChildItem -LiteralPath $script:BatchesDir -Filter '*.json' -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 20
        foreach ($bf in $bFiles) {
            $bid = $bf.BaseName
            if ([IO.File]::Exists((Join-Path $script:ResultsDir ("$bid.json")))) { continue }
            $bo = Read-SharedJson $bf.FullName
            if (-not $bo) { continue }
            $reqs = @()
            if ($bo.Requests) { $reqs = @($bo.Requests) } else { $reqs = @($bid) }
            $hasLive = $false
            foreach ($rid in $reqs) {
                if ($livePendingMap.Contains([string]$rid)) { $hasLive = $true; break }
                if ([IO.File]::Exists((Join-Path $script:LeasesDir ("$rid.live"))) -and (-not [IO.File]::Exists((Join-Path $script:ResultsDir ("$rid.json"))))) {
                    $hasLive = $true; break
                }
            }
            if (-not $hasLive) { continue }
            foreach ($rid in $reqs) { $inRunningSet[[string]$rid] = $true }
            $startLocal = Parse-UtcToLocal ([string]$bo.StartedUtc)
            $runSec = if ($startLocal) { [Math]::Max(0.0, ($now - $startLocal).TotalSeconds) } else { 0.0 }
            $script:State.RunningBatches.Add([pscustomobject]@{
                Id           = $bid
                Kind         = if ($bo.Kind) { [string]$bo.Kind } else { 'Task' }
                Workers      = if ($bo.Workers) { [int]$bo.Workers } else { 0 }
                Requests     = $reqs
                MergedCount  = $reqs.Count
                Label        = if ($bo.Label) { [string]$bo.Label } else { '' }
                Admission    = if ($bo.Admission) { [string]$bo.Admission } else { 'FIFO' }
                DevLane      = [bool]$bo.DevLane
                UseStable    = [bool]$bo.UseStable
                Started      = $startLocal
                RunSeconds   = $runSec
                WaitSeconds  = if ($bo.WaitSeconds) { [double]$bo.WaitSeconds } else { 0.0 }
                LogPath      = Resolve-BatchLogPath $bid ''
            })
        }
    }

    # 3. 识别仍在排队的 Tickets（未进入任何运行批次）
    $script:State.QueuedTickets.Clear()
    foreach ($pt in $livePendingList) {
        if (-not $inRunningSet.ContainsKey($pt.Id)) {
            $script:State.QueuedTickets.Add($pt)
        }
    }

    # 4. 读取近期已完成的 Results（按时间倒序）
    $script:State.RecentReceipts.Clear()
    $latestEditorResult = $null
    $latestAnyResult    = $null
    if ([IO.Directory]::Exists($script:ResultsDir)) {
        $rFiles = Get-ChildItem -LiteralPath $script:ResultsDir -Filter '*.json' -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First ([Math]::Max(15, $RecentCount + 5))
        foreach ($rf in $rFiles) {
            $ro = Read-SharedJson $rf.FullName
            if (-not $ro) { continue }
            $id = $rf.BaseName
            if (-not $ro.PSObject.Properties['Id']) {
                $ro | Add-Member -NotePropertyName 'Id' -NotePropertyValue $id -Force
            }
            $endLocal = Parse-UtcToLocal ([string]$ro.EndedUtc)
            if (-not $endLocal) { $endLocal = $rf.LastWriteTime }
            $recWrap = [pscustomobject]@{
                Id               = $id
                Batch            = if ($ro.Batch) { [string]$ro.Batch } else { $id }
                Kind             = if ($ro.Kind) { [string]$ro.Kind } else { 'Task' }
                State            = if ($ro.State) { [string]$ro.State } else { '' }
                ExitCode         = $ro.ExitCode
                Reused           = [bool]$ro.Reused
                ReuseMode        = [string]$ro.ReuseMode
                LinkedModule     = [bool]$ro.LinkedModule
                LinkPlan         = [string]$ro.LinkPlan
                LinkActual       = [string]$ro.LinkActual
                LinkFallback     = [bool]$ro.LinkFallback
                CppCompleted     = if ($null -ne $ro.CppCompleted) { [int]$ro.CppCompleted } else { 0 }
                Completed        = if ($null -ne $ro.Completed) { [int]$ro.Completed } else { 0 }
                Total            = if ($null -ne $ro.Total) { [int]$ro.Total } else { 0 }
                WaitSeconds      = if ($null -ne $ro.WaitSeconds) { [double]$ro.WaitSeconds } else { 0.0 }
                BuildSeconds     = if ($null -ne $ro.BuildSeconds) { [double]$ro.BuildSeconds } else { 0.0 }
                RunSeconds       = if ($null -ne $ro.RunSeconds) { [double]$ro.RunSeconds } else { 0.0 }
                PublishedSlot    = [string]$ro.PublishedSlot
                IntegrityState   = [string]$ro.IntegrityState
                CheckedObjects   = if ($null -ne $ro.CheckedObjects) { [int]$ro.CheckedObjects } else { 0 }
                CheckedTypes     = if ($null -ne $ro.CheckedTypes) { [int]$ro.CheckedTypes } else { 0 }
                LayoutMismatches = if ($null -ne $ro.LayoutMismatches) { [int]$ro.LayoutMismatches } else { 0 }
                Detail           = if ($ro.Detail) { Recover-Msvc936Line ([string]$ro.Detail) } else { '' }
                AbortedEarly     = [bool]$ro.AbortedEarly
                AbortReason      = [string]$ro.AbortReason
                ChangedPaths     = if ($ro.ChangedPaths) { @($ro.ChangedPaths) } else { @() }
                Log              = [string]$ro.Log
                Label            = [string]$ro.Label
                EndedLocal       = $endLocal
                DeliveryTag      = Get-ReceiptDeliveryTag $ro
            }
            if (-not $latestAnyResult) { $latestAnyResult = $recWrap }
            if (-not $latestEditorResult -and $recWrap.Kind -eq 'Editor') { $latestEditorResult = $recWrap }
            if ($script:State.RecentReceipts.Count -lt $RecentCount) {
                $script:State.RecentReceipts.Add($recWrap)
            }
        }
    }

    # 5. 选定主追踪目标：运行中 Editor/Native > 运行中其他 V4.2 > 排队中 Editor > 最近已完成 Editor
    $activeEditor = $null
    $activeOther  = $null
    foreach ($rb in $script:State.RunningBatches) {
        if ($rb.Kind -in @('Editor', 'Native')) { $activeEditor = $rb; break }
    }
    if (-not $activeEditor -and $script:State.RunningBatches.Count -gt 0) {
        $activeOther = $script:State.RunningBatches[0]
    }
    $queuedEditor = $null
    foreach ($qt in $script:State.QueuedTickets) {
        if ($qt.Kind -in @('Editor', 'Native')) { $queuedEditor = $qt; break }
    }

    $targetBatchId = ''
    $targetLogPath = ''

    if ($activeEditor) {
        $script:State.IsActive         = $true
        $script:State.BatchWorkers     = $activeEditor.Workers
        $script:State.BatchMergedCount = $activeEditor.MergedCount
        $script:State.BatchAdmission   = $activeEditor.Admission
        $script:State.BatchLabel       = $activeEditor.Label
        $script:State.BatchStartTime   = $activeEditor.Started
        $script:State.WaitElapsedSec   = $activeEditor.WaitSeconds
        $script:State.WaitReason       = ''
        $targetBatchId = $activeEditor.Id
        $targetLogPath = $activeEditor.LogPath
    } elseif ($queuedEditor) {
        $script:State.IsActive         = $true
        $script:State.BatchWorkers     = 0
        $script:State.BatchMergedCount = 1
        $script:State.BatchAdmission   = ''
        $script:State.BatchLabel       = $queuedEditor.Label
        $script:State.BatchStartTime   = $queuedEditor.Submitted
        $script:State.WaitElapsedSec   = $queuedEditor.WaitSeconds
        $script:State.WaitReason       = $queuedEditor.WaitReason
        $targetBatchId = $queuedEditor.Id
        $targetLogPath = ''
    } elseif ($activeOther) {
        $script:State.IsActive         = $true
        $script:State.BatchWorkers     = $activeOther.Workers
        $script:State.BatchMergedCount = $activeOther.MergedCount
        $script:State.BatchAdmission   = $activeOther.Admission
        $script:State.BatchLabel       = $activeOther.Label
        $script:State.BatchStartTime   = $activeOther.Started
        $script:State.WaitElapsedSec   = $activeOther.WaitSeconds
        $script:State.WaitReason       = ''
        $targetBatchId = $activeOther.Id
        $targetLogPath = ''
    } else {
        $script:State.IsActive       = $false
        $script:State.LatestResult   = if ($latestEditorResult) { $latestEditorResult } else { $latestAnyResult }
        $script:State.WaitReason     = ''
        if ($script:State.LatestResult) {
            $lr = $script:State.LatestResult
            $script:State.BatchWorkers     = 0
            $script:State.BatchMergedCount = 1
            $script:State.BatchLabel       = $lr.Label
            $script:State.WaitElapsedSec   = $lr.WaitSeconds
            $targetBatchId = $lr.Batch
            $targetLogPath = Resolve-BatchLogPath $lr.Batch $lr.Log
        }
    }

    # 6. 若目标批次或日志切换，重置增量解析状态
    if ($targetBatchId -ne $script:State.TrackedBatchId -or ($targetLogPath -and $targetLogPath -ne $script:State.PrimaryLogPath)) {
        $script:State.TrackedBatchId = $targetBatchId
        $script:State.PrimaryLogPath = $targetLogPath
        $script:State.PrimaryLogCreatedUtc = [datetime]::MinValue
        Reset-LogMetrics
    }

    # 7. 增量读取主编译日志
    if ($script:State.PrimaryLogPath -and [IO.File]::Exists($script:State.PrimaryLogPath)) {
        try {
            $fi = New-Object System.IO.FileInfo($script:State.PrimaryLogPath)
            if ($script:State.PrimaryLogCreatedUtc -ne [datetime]::MinValue -and $fi.CreationTimeUtc -ne $script:State.PrimaryLogCreatedUtc) {
                Reset-LogMetrics
            }
            $script:State.PrimaryLogCreatedUtc = $fi.CreationTimeUtc
            $script:State.LastLogWrite         = $fi.LastWriteTime
        } catch {}

        $off = $script:State.PrimaryOffset
        $buf = $script:State.PrimaryLineBuf
        $newLines = Read-AppendedLines -Path $script:State.PrimaryLogPath -Offset ([ref]$off) -LineBuf ([ref]$buf)
        $script:State.PrimaryOffset  = $off
        $script:State.PrimaryLineBuf = $buf

        $prevDone = $script:State.DoneActions
        foreach ($ln in $newLines) {
            Parse-BuildLogLine $ln
            Add-TailLine $ln
        }

        if ($activeEditor -and $script:State.TotalActions -gt 0 -and $script:State.DoneActions -gt 0) {
            if ($script:State.SpeedSamples.Count -eq 0 -or $script:State.DoneActions -ne $prevDone) {
                $script:State.SpeedSamples.Add([pscustomobject]@{ Time = $now; Done = $script:State.DoneActions })
                while ($script:State.SpeedSamples.Count -gt 120) {
                    $script:State.SpeedSamples.RemoveAt(0)
                }
            }
        }
    } else {
        $script:State.LastLogWrite = $null
    }

    # 读取 V4.2 资源采样（resources.jsonl）
    if ($activeEditor) { Update-ResourceSample $activeEditor.Id }
    elseif ($script:State.LatestResult) { Update-ResourceSample $script:State.LatestResult.Batch }

    # 8. 归结 6 阶段胶囊与顶栏状态
    if ($activeEditor) {
        $pubFile = Join-Path $script:V4Dir ("publish-$($activeEditor.Id).json")
        $txFile  = Join-Path $script:V4Dir 'transaction.json'
        $isPublishing = ([IO.File]::Exists($pubFile) -or [IO.File]::Exists($txFile))
        $laneText = if ($activeEditor.DevLane) { 'V4.2 隔离开发道' } else { 'V4.2 队列原生' }
        $script:State.ModeLabel = ("{0} · {1} 路 · {2}" -f $laneText, $activeEditor.Workers, $activeEditor.Admission)
        $script:State.BadgeText = if ($activeEditor.MergedCount -gt 1) {
            "$($script:State.TargetName) · 合批 $($activeEditor.MergedCount) 项"
        } else {
            "$($script:State.TargetName) · #$((Short-BatchId $activeEditor.Id))"
        }

        if ($script:State.UbtResult -eq 'Failed') {
            $script:State.RunKind      = 'FAILED'
            $script:State.StageVerify  = 'Pending'
            $script:State.StagePublish = 'Pending'
        } elseif ($isPublishing) {
            $script:State.RunKind      = 'PUBLISH'
            $script:State.StageQueue   = 'Done'
            $script:State.StageUht     = 'Done'
            $script:State.StageCompile = 'Done'
            if ($script:State.StageLink -eq 'Pending' -or $script:State.StageLink -eq 'Active') { $script:State.StageLink = 'Done' }
            $script:State.StageVerify  = 'Done'
            $script:State.StagePublish = 'Active'
            $script:State.CurrentActivity = 'V4.2 独占窗口：双槽原子替换正式 DLL/PDB 并独立读回校验...'
        } elseif ($script:State.UbtResult -eq 'Succeeded') {
            $script:State.RunKind      = 'VERIFY'
            $script:State.StageVerify  = 'Active'
            $script:State.StagePublish = 'Pending'
            $script:State.CurrentActivity = 'UBT 原生已完成：V4.2 正在核验 CodeView 对象与类型内存布局...'
        } elseif (($script:State.StageLink -eq 'Active' -and $script:State.StageCompile -eq 'Done') -or ($script:State.LinkerCount -gt 0 -and $script:State.CompilerCount -eq 0)) {
            $script:State.RunKind      = 'LINK'
            $script:State.StageQueue   = 'Done'
            $script:State.StageUht     = 'Done'
            $script:State.StageCompile = 'Done'
            $script:State.StageLink    = 'Active'
            $script:State.StageVerify  = 'Pending'
            $script:State.StagePublish = 'Pending'
        } elseif ($script:State.StageCompile -eq 'Active' -or $script:State.TotalActions -gt 0 -or $script:State.CompilerCount -gt 0) {
            $script:State.RunKind      = 'COMPILE'
            $script:State.StageQueue   = 'Done'
            $script:State.StageUht     = 'Done'
            $script:State.StageCompile = 'Active'
            $script:State.StageLink    = 'Pending'
            $script:State.StageVerify  = 'Pending'
            $script:State.StagePublish = 'Pending'
        } elseif ($script:State.StageUht -eq 'Active' -or $script:State.UhtCount -gt 0) {
            $script:State.RunKind      = 'UHT'
            $script:State.StageQueue   = 'Done'
            $script:State.StageUht     = 'Active'
            $script:State.StageCompile = 'Pending'
            $script:State.StageLink    = 'Pending'
            $script:State.StageVerify  = 'Pending'
            $script:State.StagePublish = 'Pending'
        } else {
            $script:State.RunKind      = 'PREPARE'
            $script:State.StageQueue   = 'Active'
            $script:State.StageUht     = 'Pending'
            $script:State.StageCompile = 'Pending'
            $script:State.StageLink    = 'Pending'
            $script:State.StageVerify  = 'Pending'
            $script:State.StagePublish = 'Pending'
            if (-not $script:State.PrimaryLogPath) {
                $script:State.CurrentActivity = 'V4.2 已获准窗口：同步私有源码树、输入指纹预检与依赖图准备中...'
            }
        }
    } elseif ($queuedEditor) {
        $script:State.RunKind      = 'QUEUE_WAIT'
        $script:State.StageQueue   = 'Active'
        $script:State.StageUht     = 'Pending'
        $script:State.StageCompile = 'Pending'
        $script:State.StageLink    = 'Pending'
        $script:State.StageVerify  = 'Pending'
        $script:State.StagePublish = 'Pending'
        $rank = 1
        foreach ($qt in $script:State.QueuedTickets) {
            if ($qt.Id -eq $queuedEditor.Id) { break }
            $rank++
        }
        $reason = if ($queuedEditor.WaitReason) { Short-WaitReason $queuedEditor.WaitReason } else { '等待执行窗口与资源准入' }
        $script:State.ModeLabel       = "V4.2 排队第 $rank 位"
        $script:State.BadgeText       = "排队 #$rank · $($queuedEditor.Kind)"
        $script:State.CurrentActivity = "等待窗口：$reason"
    } elseif ($activeOther) {
        $script:State.RunKind      = 'OTHER_TASK'
        $script:State.StageQueue   = 'Done'
        $script:State.StageUht     = 'Skipped'
        $script:State.StageCompile = 'Skipped'
        $script:State.StageLink    = 'Skipped'
        $script:State.StageVerify  = 'Skipped'
        $script:State.StagePublish = 'Skipped'
        $script:State.ModeLabel       = "V4.2 非编译窗口（$($activeOther.Kind)）"
        $script:State.BadgeText       = "$($activeOther.Kind) · #$((Short-BatchId $activeOther.Id))"
        $lbl = if ($activeOther.Label) { $activeOther.Label } else { $activeOther.Kind }
        if ($lbl.Length -gt 90) { $lbl = $lbl.Substring(0, 87) + '...' }
        $script:State.CurrentActivity = "当前由 $($activeOther.Kind) 占用队列窗口：$lbl"
    } elseif ($script:State.LatestResult) {
        $lr = $script:State.LatestResult
        # 若结果带回详细报错而日志未捕获（或 InputsChanged），补入错误摘要框
        if ($lr.Detail -and $script:State.ErrorLines.Count -eq 0 -and $lr.State -ne 'Succeeded') {
            Add-ErrorLine $lr.Detail
            if ($script:State.ErrorCount -eq 0) { $script:State.ErrorCount = 1 }
        }
        if ($lr.State -eq 'InputsChanged' -and $lr.ChangedPaths.Count -gt 0 -and $script:State.ErrorLines.Count -le 1) {
            foreach ($cp in ($lr.ChangedPaths | Select-Object -First 8)) {
                Add-ErrorLine ("输入变动: $cp")
            }
        }
        if ($script:State.TotalActions -eq 0 -and $lr.Total -gt 0) {
            $script:State.TotalActions = $lr.Total
            $script:State.DoneActions  = $lr.Completed
            $script:State.CppDone      = $lr.CppCompleted
        }

        $slotStr = if ($lr.PublishedSlot) { "槽位 $($lr.PublishedSlot)" } elseif ($script:State.ActiveSlot) { "槽位 $($script:State.ActiveSlot)" } else { '' }
        $script:State.BadgeText = ("最近 #{0} · {1}" -f (Short-BatchId $lr.Batch), $lr.DeliveryTag)

        if ($lr.State -eq 'Succeeded') {
            $script:State.StageQueue   = 'Done'
            $script:State.StageVerify  = 'Done'
            $script:State.StagePublish = 'Done'
            if ($lr.Reused) {
                $script:State.RunKind      = 'REUSED'
                $script:State.StageUht     = 'Skipped'
                $script:State.StageCompile = 'Skipped'
                $script:State.StageLink    = 'Skipped'
                $script:State.ModeLabel    = "命中复用 ($($lr.ReuseMode)) · 零原生编译"
                $script:State.CurrentActivity = "最近编译命中 180s 短时复用（$($lr.ReuseMode)），核验通过并放行。"
            } elseif (-not $lr.LinkedModule -and ($lr.Total -eq 0 -or $lr.LinkActual -eq 'NoMainLink')) {
                $script:State.RunKind      = 'UP_TO_DATE'
                $script:State.StageUht     = 'Done'
                $script:State.StageCompile = 'Done'
                $script:State.StageLink    = 'Skipped'
                $script:State.ModeLabel    = "零动作 · 已是最新 · $slotStr"
                $script:State.CurrentActivity = "最近构建零动作（已是最新），已完成 V4.2 完整性复核。"
            } else {
                $script:State.RunKind      = 'SUCCEEDED'
                $script:State.StageUht     = 'Done'
                $script:State.StageCompile = 'Done'
                $script:State.StageLink    = 'Done'
                $script:State.ModeLabel    = ("实链发布 · Link={0}->{1} · {2}" -f $lr.LinkPlan, $lr.LinkActual, $slotStr)
                $script:State.CurrentActivity = ("最近构建实链发布成功（C++ {0} / 总 {1} · 校验 {2} 对象 / {3} 类型 · {4}）" -f $lr.CppCompleted, $lr.Total, $lr.CheckedObjects, $lr.CheckedTypes, $slotStr)
            }
        } elseif ($lr.State -eq 'InputsChanged') {
            $script:State.RunKind      = 'DRIFT'
            $script:State.StageQueue   = 'Done'
            $script:State.StageUht     = 'Done'
            $script:State.StageCompile = 'Done'
            $script:State.StageLink    = if ($lr.LinkedModule) { 'Done' } else { 'Skipped' }
            $script:State.StageVerify  = 'Failed'
            $script:State.StagePublish = 'Pending'
            $script:State.ModeLabel    = '并发源改动 · 拦截发布'
            $script:State.CurrentActivity = '构建期间检测到并发源码改动（InputsChanged），未替换正式 DLL。'
        } else {
            $script:State.RunKind      = 'FAILED'
            $script:State.StageQueue   = 'Done'
            if ($script:State.StageUht -eq 'Pending') { $script:State.StageUht = 'Done' }
            if ($script:State.StageLink -eq 'Active' -or $lr.LinkActual -eq 'LinkFailed') {
                $script:State.StageCompile = 'Done'
                $script:State.StageLink    = 'Failed'
            } else {
                $script:State.StageCompile = 'Failed'
                $script:State.StageLink    = 'Pending'
            }
            $script:State.StageVerify  = 'Pending'
            $script:State.StagePublish = 'Pending'
            $script:State.ModeLabel    = ("失败 · {0} (Exit {1}) · 原正式版已保留" -f $lr.State, $lr.ExitCode)
            $firstErr = if ($script:State.ErrorLines.Count -gt 0) { $script:State.ErrorLines[0] } else { $lr.Detail }
            if ($firstErr.Length -gt 120) { $firstErr = $firstErr.Substring(0, 117) + '...' }
            $script:State.CurrentActivity = if ($firstErr) { "失败原因：$firstErr" } else { "最近构建失败（$($lr.State) / Exit $($lr.ExitCode)）" }
        }
    } else {
        $script:State.RunKind         = 'IDLE'
        $script:State.ModeLabel       = 'V4.2 空闲'
        $script:State.BadgeText       = if ($script:State.ActiveSlot) { "正式槽位 $($script:State.ActiveSlot)" } else { '空闲' }
        $script:State.CurrentActivity = '当前无活跃编译或队列任务。'
    }
}

function Get-SpeedAndEta {
    $st = $script:State
    $now = Get-Date
    $ratePerMin = 0.0
    $elapsedText = '--'
    $etaText = '--'

    if ($st.IsActive) {
        if ($st.RunKind -eq 'QUEUE_WAIT') {
            $elapsedText = Format-Duration $st.WaitElapsedSec
            $etaText = '排队中（等待窗口释放）'
        } elseif ($st.BatchStartTime) {
            $elSec = [Math]::Max(0.0, ($now - $st.BatchStartTime).TotalSeconds)
            $elapsedText = Format-Duration $elSec
            if ($st.DoneActions -gt 0) {
                if ($st.RunKind -eq 'COMPILE') {
                    $samples = $st.SpeedSamples
                    if ($samples.Count -ge 2) {
                        $latest = $samples[$samples.Count - 1]
                        $cutoff = $latest.Time.AddSeconds(-60)
                        $anchor = $samples[0]
                        for ($i = $samples.Count - 2; $i -ge 0; $i--) {
                            $anchor = $samples[$i]
                            if ($samples[$i].Time -le $cutoff) { break }
                        }
                        $dt = ($latest.Time - $anchor.Time).TotalSeconds
                        $dd = $latest.Done - $anchor.Done
                        if ($dt -ge 5.0 -and $dd -gt 0) {
                            $ratePerMin = [Math]::Round(($dd / $dt) * 60.0, 1)
                        }
                    }
                    # 刚打开监视器或尚未凑够 5s 实时采样窗口时，立即以批次真实耗时计算平均速度（避免初始显示 0 或中途接入毛刺）
                    if ($ratePerMin -le 0.0 -and $elSec -ge 2.0) {
                        $ratePerMin = [Math]::Round(($st.DoneActions / $elSec) * 60.0, 1)
                    }
                } elseif ($st.UbtTotalSec -gt 0.5) {
                    $ratePerMin = [Math]::Round(($st.DoneActions / $st.UbtTotalSec) * 60.0, 1)
                } elseif ($elSec -ge 2.0) {
                    $ratePerMin = [Math]::Round(($st.DoneActions / $elSec) * 60.0, 1)
                }
            }
            if ($st.RunKind -eq 'COMPILE' -and $st.TotalActions -gt 0 -and $st.DoneActions -gt 0) {
                $rem = [Math]::Max(0, $st.TotalActions - $st.DoneActions)
                if ($ratePerMin -gt 0.5 -and $rem -gt 0) {
                    $etaSec = ($rem / $ratePerMin) * 60.0
                    $etaText = '约剩 ' + (Format-Duration $etaSec) + '（不含链接/发布）'
                } else {
                    $etaText = '编译收尾中...'
                }
            } elseif ($st.RunKind -eq 'LINK') {
                $etaText = '链接主模块 DLL/PDB 中...'
            } elseif ($st.RunKind -eq 'VERIFY') {
                $etaText = 'V4.2 CodeView 核验中...'
            } elseif ($st.RunKind -eq 'PUBLISH') {
                $etaText = '双槽替换（通常 20~25s）'
            } elseif ($st.RunKind -eq 'UHT') {
                $etaText = 'UHT 反射生成中...'
            } elseif ($st.RunKind -eq 'PREPARE') {
                $etaText = '同步私有源与指纹预检中...'
            } else {
                $etaText = '非编译任务运行中'
            }
        }
    } elseif ($st.LatestResult) {
        $lr = $st.LatestResult
        $totSec = if ($lr.RunSeconds -gt 0) { $lr.RunSeconds } elseif ($lr.BuildSeconds -gt 0) { $lr.BuildSeconds } else { $st.UbtTotalSec }
        $elapsedText = Format-Duration $totSec
        if ($lr.BuildSeconds -gt 0 -and $lr.Completed -gt 0) {
            $ratePerMin = [Math]::Round(($lr.Completed / $lr.BuildSeconds) * 60.0, 1)
        }
        $endStr = if ($lr.EndedLocal) { $lr.EndedLocal.ToString('HH:mm:ss') } else { '--' }
        $etaText = ("完成于 {0} · 排队 {1:F1}s · 原生 {2:F1}s" -f $endStr, $lr.WaitSeconds, $lr.BuildSeconds)
    }

    return [pscustomobject]@{
        RatePerMin = $ratePerMin
        Elapsed    = $elapsedText
        EtaText    = $etaText
    }
}

function Compute-DisplayProgress {
    $st = $script:State
    switch ($st.RunKind) {
        'COMPILE' {
            if ($st.TotalActions -gt 0) {
                $pct = [Math]::Min(99.0, [Math]::Round(100.0 * $st.DoneActions / $st.TotalActions, 1))
                return [pscustomobject]@{
                    Percent       = $pct
                    CountText     = ("构建动作 {0} / {1}（C++ {2} · 活跃 cl {3}）" -f $st.DoneActions, $st.TotalActions, $st.CppDone, $st.CompilerCount)
                    Indeterminate = $false
                }
            }
            return [pscustomobject]@{ Percent = 0.0; CountText = ("编译初始化中（活跃 cl {0}）" -f $st.CompilerCount); Indeterminate = $true }
        }
        'LINK' {
            if ($st.TotalActions -gt 0) {
                $pct = [Math]::Min(99.0, [Math]::Round(100.0 * $st.DoneActions / $st.TotalActions, 1))
                return [pscustomobject]@{
                    Percent       = $pct
                    CountText     = ("链接 DLL/LIB 中（动作 {0} / {1} · 活跃 link {2}）" -f $st.DoneActions, $st.TotalActions, $st.LinkerCount)
                    Indeterminate = $false
                }
            }
            return [pscustomobject]@{ Percent = 95.0; CountText = '链接主模块 DLL 中...'; Indeterminate = $true }
        }
        'VERIFY' {
            return [pscustomobject]@{ Percent = 97.0; CountText = 'UBT 已完成 · V4.2 对象与类型布局核验中...'; Indeterminate = $true }
        }
        'PUBLISH' {
            return [pscustomobject]@{ Percent = 99.0; CountText = 'V4.2 双槽原子发布与独立读回中...'; Indeterminate = $true }
        }
        'UHT' {
            return [pscustomobject]@{ Percent = 5.0; CountText = 'UHT 反射头文件解析与生成中...'; Indeterminate = $true }
        }
        'PREPARE' {
            return [pscustomobject]@{ Percent = 2.0; CountText = 'V4.2 同步私有源码树与输入指纹预检中...'; Indeterminate = $true }
        }
        'QUEUE_WAIT' {
            return [pscustomobject]@{ Percent = 0.0; CountText = ("V4.2 排队等待中（已等 {0}）" -f (Format-Duration $st.WaitElapsedSec)); Indeterminate = $true }
        }
        'OTHER_TASK' {
            return [pscustomobject]@{ Percent = 0.0; CountText = $st.ModeLabel; Indeterminate = $true }
        }
        'SUCCEEDED' {
            $lr = $st.LatestResult
            return [pscustomobject]@{
                Percent       = 100.0
                CountText     = ("实链发布成功 · C++ {0} / 总动作 {1} · {2}" -f $lr.CppCompleted, $lr.Total, $lr.LinkActual)
                Indeterminate = $false
            }
        }
        'UP_TO_DATE' {
            return [pscustomobject]@{ Percent = 100.0; CountText = '零动作（源码已是最新 · 核验通过）'; Indeterminate = $false }
        }
        'REUSED' {
            $lr = $st.LatestResult
            return [pscustomobject]@{ Percent = 100.0; CountText = ("命中 180s 短时复用（{0} · 无需重编）" -f $lr.ReuseMode); Indeterminate = $false }
        }
        'DRIFT' {
            return [pscustomobject]@{ Percent = 100.0; CountText = '并发源改动（InputsChanged）· 已拦截发布，等待续接'; Indeterminate = $false }
        }
        'FAILED' {
            $pct = if ($st.TotalActions -gt 0) { [Math]::Min(100.0, [Math]::Round(100.0 * $st.DoneActions / $st.TotalActions, 1)) } else { 0.0 }
            return [pscustomobject]@{
                Percent       = $pct
                CountText     = ("编译中断于 {0} / {1}（共 {2} 处报错 · 正式 DLL 未受影响）" -f $st.DoneActions, $st.TotalActions, $st.ErrorCount)
                Indeterminate = $false
            }
        }
        default {
            return [pscustomobject]@{ Percent = 0.0; CountText = 'V4.2 编译队列空闲'; Indeterminate = $false }
        }
    }
}

function Build-QueueAndRecentText {
    $st = $script:State
    $lines = New-Object System.Collections.Generic.List[string]
    $lines.Add(("=== 实时 V4.2 队列（运行 {0} · 排队 {1}）===" -f $st.RunningBatches.Count, $st.QueuedTickets.Count))
    if ($st.RunningBatches.Count -eq 0 -and $st.QueuedTickets.Count -eq 0) {
        $lines.Add('  (队列空闲，无运行或等待中的任务)')
    } else {
        foreach ($rb in $st.RunningBatches) {
            $mTag = if ($rb.MergedCount -gt 1) { " 合批$($rb.MergedCount)" } else { '' }
            $wTag = if ($rb.Workers -gt 0) { " $($rb.Workers)路" } else { '' }
            $lbl = if ($rb.Label) { $rb.Label.Trim() } else { '' }
            if ($lbl.Length -gt 36) { $lbl = $lbl.Substring(0, 33) + '...' }
            $lines.Add(("  ▶ [{0}]{1}{2} 已跑 {3} #{4} {5}" -f $rb.Kind, $wTag, $mTag, (Format-Duration $rb.RunSeconds), (Short-BatchId $rb.Id), $lbl))
        }
        $rank = 1
        foreach ($qt in $st.QueuedTickets) {
            $rsn = Short-WaitReason $qt.WaitReason
            if ($rsn.Length -gt 42) { $rsn = $rsn.Substring(0, 39) + '...' }
            $lines.Add(("  ⏳ #{0} [{1}] 等 {2} · {3}" -f $rank, $qt.Kind, (Format-Duration $qt.WaitSeconds), $rsn))
            $rank++
        }
    }

    $lines.Add('')
    $lines.Add("=== 近期 V4.2 回执（最新 $($st.RecentReceipts.Count) 条）===")
    foreach ($rec in $st.RecentReceipts) {
        $icon = if ($rec.State -eq 'Succeeded') { '✓' } elseif ($rec.State -eq 'InputsChanged') { '!' } else { '✕' }
        $tm = if ($rec.EndedLocal) { $rec.EndedLocal.ToString('HH:mm:ss') } else { '--:--:--' }
        $dur = if ($rec.BuildSeconds -gt 0) { ('{0:F0}s' -f $rec.BuildSeconds) } elseif ($rec.RunSeconds -gt 0) { ('{0:F0}s' -f $rec.RunSeconds) } else { '0s' }
        $act = if ($rec.Total -gt 0) { " $($rec.Completed)/$($rec.Total)" } elseif ($rec.CppCompleted -gt 0) { " C++:$($rec.CppCompleted)" } else { '' }
        $lines.Add(("  {0} {1} [{2}] {3}{4} · {5}" -f $tm, $icon, $rec.Kind, $rec.DeliveryTag, $act, $dur))
    }
    return ($lines -join "`r`n")
}

function Build-ErrorOrReleaseText {
    $st = $script:State
    $lines = New-Object System.Collections.Generic.List[string]
    if ($st.ErrorLines.Count -gt 0) {
        $header = if ($st.RunKind -eq 'DRIFT') {
            "=== 并发源改动详情（InputsChanged · 正式 DLL 已保护）==="
        } else {
            "=== 编译报错精要（共 $($st.ErrorCount) 处 · 已还原 MSVC 中文诊断）==="
        }
        $lines.Add($header)
        foreach ($e in $st.ErrorLines) {
            $lines.Add("  • $e")
        }
    } else {
        $lines.Add('=== 编译健康 · 正式放行门禁状态 ===')
        $lines.Add('  • 当前 0 报错（所有已解析动作正常）')
        $dllTime = if ($st.DllWriteTime) { $st.DllWriteTime.ToString('yyyy-MM-dd HH:mm:ss') } else { '未找到' }
        $lines.Add(("  • 放行状态: {0}  |  当前正式槽位: {1}" -f $st.ReleaseStatus, $(if ($st.ActiveSlot) { $st.ActiveSlot } else { '--' })))
        $lines.Add(("  • 放行批次: {0}" -f $(if ($st.ReleaseBatch) { $st.ReleaseBatch } else { '--' })))
        $lines.Add(("  • 正式 DLL: {0} ({1:F1} MiB)" -f $dllTime, $st.DllSizeMiB))
        if ($st.LatestResult -and $st.LatestResult.State -eq 'Succeeded') {
            $lr = $st.LatestResult
            $lines.Add(("  • 最近验证: {0} 对象 / {1} 类型 / 布局冲突 {2}" -f $lr.CheckedObjects, $lr.CheckedTypes, $lr.LayoutMismatches))
            $lines.Add(("  • 链接策略: Plan={0} -> Actual={1} · Fallback={2}" -f $lr.LinkPlan, $lr.LinkActual, $lr.LinkFallback))
        }
    }
    return ($lines -join "`r`n")
}

function Get-TuningProfile([string]$Mode) {
    switch ($Mode) {
        'Game' {
            return [pscustomobject]@{
                Mode='Game'; Label='游戏优先'; ReserveRamGB=3.5; RamPerWorkerGB=1.35; CommitPerWorkerGB=2.6; ElasticBonus=0; MaxWorkers=8
                Priority='BelowNormal'; ReserveCores=2; Desc='留 3.5G 内存 · 降优先级并留 2 核给游戏'
            }
        }
        'Turbo' {
            return [pscustomobject]@{
                Mode='Turbo'; Label='极速吃满'; ReserveRamGB=1.5; RamPerWorkerGB=0.95; CommitPerWorkerGB=2.4; ElasticBonus=4; MaxWorkers=16
                Priority='Normal'; ReserveCores=0; Desc='留 1.5G 防抖垫 · UBA 动态冲 16 路 · Normal 全核'
            }
        }
        default {
            return [pscustomobject]@{
                Mode='Balanced'; Label='自动平衡'; ReserveRamGB=2.0; RamPerWorkerGB=1.10; CommitPerWorkerGB=2.5; ElasticBonus=2; MaxWorkers=14
                Priority='BelowNormal'; ReserveCores=0; Desc='留 2.0G 安全垫 · UBA 弹性提速 · BelowNormal 全核'
            }
        }
    }
}

function Read-TuningConfig {
    $obj = Read-SharedJson $script:TuningPath
    $mode = 'Balanced'
    $autoFailFast = $true
    $grace = 4
    if ($obj) {
        if ($obj.Mode -in @('Game','Balanced','Turbo')) { $mode = [string]$obj.Mode }
        if ($null -ne $obj.PSObject.Properties['AutoFailFast']) { $autoFailFast = [bool]$obj.AutoFailFast }
        if ($null -ne $obj.PSObject.Properties['FailFastGraceSeconds']) {
            $g = [int]$obj.FailFastGraceSeconds
            if ($g -ge 1 -and $g -le 30) { $grace = $g }
        }
    }
    return [pscustomobject]@{ Mode=$mode; AutoFailFast=$autoFailFast; FailFastGraceSeconds=$grace }
}

function Write-TuningConfig([string]$Mode, [bool]$AutoFailFast, [int]$GraceSeconds = 4) {
    if ($Mode -notin @('Game','Balanced','Turbo')) { $Mode = 'Balanced' }
    if ($GraceSeconds -lt 1 -or $GraceSeconds -gt 30) { $GraceSeconds = 4 }
    $tmp = $null
    try {
        if (-not [IO.Directory]::Exists($script:V4Dir)) {
            [void][IO.Directory]::CreateDirectory($script:V4Dir)
        }
        $payload = [ordered]@{
            Mode                 = $Mode
            AutoFailFast         = $AutoFailFast
            FailFastGraceSeconds = $GraceSeconds
            UpdatedUtc           = [DateTime]::UtcNow.ToString('o')
            ApplyLivePriority    = $true
        }
        $json = $payload | ConvertTo-Json -Depth 4
        $tmp  = "$($script:TuningPath).$([Guid]::NewGuid().ToString('N')).tmp"
        [IO.File]::WriteAllText($tmp, $json, (New-Object System.Text.UTF8Encoding($false)))
        if ([IO.File]::Exists($script:TuningPath)) {
            [IO.File]::Replace($tmp, $script:TuningPath, $null)
        } else {
            [IO.File]::Move($tmp, $script:TuningPath)
        }
    } catch {
        try { if ($tmp -and [IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) } } catch {}
    }
}

function Write-BuildCancelRequest([string]$BatchId, [string]$Reason, [int]$ErrCount) {
    if ([string]::IsNullOrWhiteSpace($BatchId)) { return $false }
    $tmp = $null
    try {
        if (-not [IO.Directory]::Exists($script:V4Dir)) {
            [void][IO.Directory]::CreateDirectory($script:V4Dir)
        }
        $payload = [ordered]@{
            Batch        = $BatchId
            Reason       = $Reason
            ErrorCount   = $ErrCount
            Source       = 'Watch-BuildProgress'
            RequestedUtc = [DateTime]::UtcNow.ToString('o')
        }
        $json = $payload | ConvertTo-Json -Depth 4
        $tmp  = "$($script:CancelReqPath).$([Guid]::NewGuid().ToString('N')).tmp"
        [IO.File]::WriteAllText($tmp, $json, (New-Object System.Text.UTF8Encoding($false)))
        if ([IO.File]::Exists($script:CancelReqPath)) {
            [IO.File]::Replace($tmp, $script:CancelReqPath, $null)
        } else {
            [IO.File]::Move($tmp, $script:CancelReqPath)
        }
        return $true
    } catch {
        try { if ($tmp -and [IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) } } catch {}
        return $false
    }
}

function Update-CancelPendingState {
    $script:State.CancelPending      = $false
    $script:State.CancelPendingBatch = ''
    $obj = Read-SharedJson $script:CancelReqPath
    if ($obj -and $obj.Batch) {
        $b = [string]$obj.Batch
        if ($script:State.IsActive -and $script:State.TrackedBatchId -and ($b -ceq $script:State.TrackedBatchId -or $b -eq 'ACTIVE')) {
            $script:State.CancelPending      = $true
            $script:State.CancelPendingBatch = $b
        }
    }
}

function Can-AbortCurrentBuild {
    $st = $script:State
    return ($st.IsActive -and [bool]$st.TrackedBatchId -and ($st.RunKind -in @('PREPARE','UHT','COMPILE','LINK','VERIFY')))
}

function Estimate-NextBatchWorkers([string]$Mode, [double]$RamGB, [double]$CommitGB) {
    $p = Get-TuningProfile $Mode
    if ($RamGB -lt 4.5) { return 0 }
    $ramB = [int][Math]::Floor(($RamGB - $p.ReserveRamGB) / $p.RamPerWorkerGB)
    $comB = [int][Math]::Floor(($CommitGB - 4.0) / $p.CommitPerWorkerGB)
    $base = [Math]::Min($ramB, $comB)
    if ($base -le 0) { return 0 }
    $elastic = if ($base -ge 2 -and $RamGB -ge 8.0 -and $CommitGB -ge 16.0) { [int]$p.ElasticBonus } else { 0 }
    return [Math]::Max(0, [Math]::Min($base + $elastic, [Math]::Min($comB, [Math]::Min([int]$p.MaxWorkers, [Environment]::ProcessorCount))))
}

function Apply-LiveCompilerTuning([string]$Mode) {
    # 仅调整 cl.exe 优先级与 CPU 亲和（不中断编译、不触碰 link/UE/游戏进程；Snapshot 模式永不调用）
    $p = Get-TuningProfile $Mode
    $nCpu = [Math]::Min([Environment]::ProcessorCount, 62)
    $allMask = ([int64]1 -shl $nCpu) - 1
    $targetMask = if ($p.ReserveCores -gt 0 -and $nCpu -ge 6) {
        $allMask -band (-bnot (([int64]1 -shl $p.ReserveCores) - 1))
    } else {
        $allMask
    }
    $targetPtr = [IntPtr]::new($targetMask)
    $targetPrio = [System.Diagnostics.ProcessPriorityClass]$p.Priority
    $applied = 0
    try {
        $clProcs = Get-Process -Name cl -ErrorAction Ignore
        foreach ($proc in $clProcs) {
            try {
                if ($proc.PriorityClass -ne $targetPrio) { $proc.PriorityClass = $targetPrio }
                if ($proc.ProcessorAffinity -ne $targetPtr) { $proc.ProcessorAffinity = $targetPtr }
                $applied++
            } catch {}
        }
    } catch {}
    return $applied
}

# --- 无头自检模式（验证全链路 V4.2 队列/日志/报错解析零报错，绝不弹窗） ---
if ($Snapshot) {
    Update-BuildState
    $tcfg = Read-TuningConfig
    $script:State.TuningMode           = $tcfg.Mode
    $script:State.AutoFailFast         = $tcfg.AutoFailFast
    $script:State.FailFastGraceSeconds = $tcfg.FailFastGraceSeconds
    Update-CancelPendingState
    $script:State.EstNextWorkers = Estimate-NextBatchWorkers $script:State.TuningMode $script:State.AvailRamGB $script:State.AvailCommitGB
    $m = Get-SpeedAndEta
    $prog = Compute-DisplayProgress
    Write-Output 'SNAPSHOT_OK'
    Write-Output ("Active={0} | RunKind={1} | Batch={2} | Mode={3}" -f $script:State.IsActive, $script:State.RunKind, $script:State.TrackedBatchId, $script:State.ModeLabel)
    Write-Output ("Tuning: Mode={0} | AutoFailFast={1}({2}s) | CanAbort={3} | CancelPending={4} | EstNextWorkers={5} (Game={6} Balanced={7} Turbo={8})" -f $script:State.TuningMode, $script:State.AutoFailFast, $script:State.FailFastGraceSeconds, (Can-AbortCurrentBuild), $script:State.CancelPending, $script:State.EstNextWorkers, (Estimate-NextBatchWorkers 'Game' $script:State.AvailRamGB $script:State.AvailCommitGB), (Estimate-NextBatchWorkers 'Balanced' $script:State.AvailRamGB $script:State.AvailCommitGB), (Estimate-NextBatchWorkers 'Turbo' $script:State.AvailRamGB $script:State.AvailCommitGB))
    Write-Output ("Stages: Queue={0} UHT={1} Compile={2} Link={3} Verify={4} Publish={5}" -f $script:State.StageQueue, $script:State.StageUht, $script:State.StageCompile, $script:State.StageLink, $script:State.StageVerify, $script:State.StagePublish)
    Write-Output ("Progress: {0}% ({1}) | Actions={2}/{3} Cpp={4} | Speed={5}/min | Elapsed={6} | ETA={7}" -f $prog.Percent, $prog.CountText, $script:State.DoneActions, $script:State.TotalActions, $script:State.CppDone, $m.RatePerMin, $m.Elapsed, $m.EtaText)
    Write-Output ("Resources: AvailRAM={0}GB/{1}GB CommitFree={2}GB ToolchainMem={3}GB | cl={4} link={5} uht={6} ubtPid={7} | ResCpu={8}% CompPct={9}%" -f $script:State.AvailRamGB, $script:State.TotalRamGB, $script:State.AvailCommitGB, $script:State.ToolchainMemGB, $script:State.CompilerCount, $script:State.LinkerCount, $script:State.UhtCount, $script:State.UbtPid, $script:State.ResCpuPct, $script:State.ResCompilerPct)
    Write-Output ("Release: status={0} slot={1} batch={2} | DLL={3} ({4}MiB)" -f $script:State.ReleaseStatus, $script:State.ActiveSlot, (Short-BatchId $script:State.ReleaseBatch), $(if ($script:State.DllWriteTime) { $script:State.DllWriteTime.ToString('HH:mm:ss') } else { '--' }), $script:State.DllSizeMiB)
    Write-Output ("Queue: Running={0} Queued={1} Recent={2} | Errors={3} Warnings={4}" -f $script:State.RunningBatches.Count, $script:State.QueuedTickets.Count, $script:State.RecentReceipts.Count, $script:State.ErrorCount, $script:State.WarningCount)
    foreach ($rb in $script:State.RunningBatches) {
        Write-Output ("  RUN  [{0}] {1}w merged={2} run={3} id={4}" -f $rb.Kind, $rb.Workers, $rb.MergedCount, (Format-Duration $rb.RunSeconds), $rb.Id)
    }
    foreach ($qt in $script:State.QueuedTickets) {
        Write-Output ("  WAIT [{0}] wait={1} reason={2} id={3}" -f $qt.Kind, (Format-Duration $qt.WaitSeconds), (Short-WaitReason $qt.WaitReason), $qt.Id)
    }
    foreach ($rec in ($script:State.RecentReceipts | Select-Object -First 4)) {
        $tm = if ($rec.EndedLocal) { $rec.EndedLocal.ToString('HH:mm:ss') } else { '--:--:--' }
        Write-Output ("  REC  {0} [{1}] {2} ({3}/{4} {5:F0}s)" -f $tm, $rec.Kind, $rec.DeliveryTag, $rec.Completed, $rec.Total, $rec.BuildSeconds)
    }
    if ($script:State.ErrorLines.Count -gt 0) {
        Write-Output ("TopError: " + $script:State.ErrorLines[0])
    }
    Write-Output ("PrimaryLog={0}" -f $script:State.PrimaryLogPath)
    exit 0
}

# --- 原生 WPF 暗色冷钢仪表盘界面 ---
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase

[xml]$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="FPSGAME 编译实时监视器 V1"
        Width="1100" Height="770" MinWidth="900" MinHeight="640"
        WindowStartupLocation="CenterScreen"
        Background="#0B1120" Foreground="#E2E8F0"
        FontFamily="Microsoft YaHei UI, Segoe UI">
    <Window.Resources>
        <Style x:Key="Card" TargetType="Border">
            <Setter Property="Background" Value="#111C31"/>
            <Setter Property="BorderBrush" Value="#1E293B"/>
            <Setter Property="BorderThickness" Value="1"/>
            <Setter Property="CornerRadius" Value="8"/>
            <Setter Property="Padding" Value="14,10"/>
        </Style>
        <Style x:Key="ActionBtn" TargetType="Button">
            <Setter Property="Background" Value="#1E293B"/>
            <Setter Property="Foreground" Value="#E2E8F0"/>
            <Setter Property="BorderBrush" Value="#334155"/>
            <Setter Property="BorderThickness" Value="1"/>
            <Setter Property="Padding" Value="12,6"/>
            <Setter Property="Margin" Value="0,0,8,0"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="FontSize" Value="12"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}"
                                BorderThickness="{TemplateBinding BorderThickness}" CornerRadius="6" Padding="{TemplateBinding Padding}">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="Background" Value="#2A3A54"/>
                                <Setter TargetName="bd" Property="BorderBrush" Value="#38BDF8"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>
        <Style x:Key="TuneBtn" TargetType="Button">
            <Setter Property="Background" Value="Transparent"/>
            <Setter Property="Foreground" Value="#94A3B8"/>
            <Setter Property="BorderBrush" Value="Transparent"/>
            <Setter Property="BorderThickness" Value="1"/>
            <Setter Property="Padding" Value="9,3"/>
            <Setter Property="Margin" Value="2,0"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="FontSize" Value="11.5"/>
            <Setter Property="FontWeight" Value="SemiBold"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}"
                                BorderThickness="{TemplateBinding BorderThickness}" CornerRadius="5" Padding="{TemplateBinding Padding}">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="BorderBrush" Value="#38BDF8"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>
        <Style x:Key="AbortBtn" TargetType="Button">
            <Setter Property="Background" Value="#1E293B"/>
            <Setter Property="Foreground" Value="#64748B"/>
            <Setter Property="BorderBrush" Value="#334155"/>
            <Setter Property="BorderThickness" Value="1"/>
            <Setter Property="Padding" Value="10,3"/>
            <Setter Property="Cursor" Value="Hand"/>
            <Setter Property="FontSize" Value="11.5"/>
            <Setter Property="FontWeight" Value="SemiBold"/>
            <Setter Property="Template">
                <Setter.Value>
                    <ControlTemplate TargetType="Button">
                        <Border x:Name="bd" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}"
                                BorderThickness="{TemplateBinding BorderThickness}" CornerRadius="5" Padding="{TemplateBinding Padding}">
                            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
                        </Border>
                        <ControlTemplate.Triggers>
                            <Trigger Property="IsEnabled" Value="False">
                                <Setter TargetName="bd" Property="Opacity" Value="0.45"/>
                            </Trigger>
                            <Trigger Property="IsMouseOver" Value="True">
                                <Setter TargetName="bd" Property="BorderBrush" Value="#F87171"/>
                            </Trigger>
                        </ControlTemplate.Triggers>
                    </ControlTemplate>
                </Setter.Value>
            </Setter>
        </Style>
    </Window.Resources>

    <Grid Margin="16">
        <Grid.RowDefinitions>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="Auto"/>
            <RowDefinition Height="*"/>
            <RowDefinition Height="Auto"/>
        </Grid.RowDefinitions>

        <!-- 顶栏 -->
        <Grid Grid.Row="0" Margin="0,0,0,10">
            <Grid.ColumnDefinitions>
                <ColumnDefinition Width="*"/>
                <ColumnDefinition Width="Auto"/>
            </Grid.ColumnDefinitions>
            <StackPanel Orientation="Vertical">
                <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
                    <TextBlock Text="FPSGAME 编译实时监视器" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC"/>
                    <Border x:Name="StatusBadge" CornerRadius="11" Padding="10,3" Margin="12,0,0,0" Background="#0C4A6E" VerticalAlignment="Center">
                        <TextBlock x:Name="StatusText" Text="初始化..." FontSize="12" FontWeight="SemiBold" Foreground="#7DD3FC"/>
                    </Border>
                    <Border x:Name="TargetBadge" CornerRadius="11" Padding="9,3" Margin="8,0,0,0" Background="#1E293B" VerticalAlignment="Center" Visibility="Collapsed">
                        <TextBlock x:Name="TargetText" Text="" FontSize="12" FontWeight="SemiBold" Foreground="#FDE68A"/>
                    </Border>
                </StackPanel>
                <TextBlock x:Name="SubHeaderText" Text="纯只读监视 · 全链路追踪 V4.2 排队 / UHT / C++ 编译 / 链接 / 布局核验 / 双槽发布" FontSize="12" Foreground="#94A3B8" Margin="0,4,0,0"/>
                <TextBlock x:Name="ReleaseStatusText" Text="正式门禁：检测中..." FontSize="11.5" Foreground="#38BDF8" Margin="0,2,0,0" TextTrimming="CharacterEllipsis"/>
            </StackPanel>
            <StackPanel Grid.Column="1" Orientation="Vertical" HorizontalAlignment="Right" VerticalAlignment="Center">
                <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,0,0,5">
                    <CheckBox x:Name="TopMostCheck" Content="窗口置顶" Foreground="#CBD5E1" VerticalAlignment="Center" Margin="0,0,12,0" FontSize="11.5"/>
                    <TextBlock x:Name="LastRefreshText" Text="刷新: --:--:--" FontSize="11.5" Foreground="#64748B" VerticalAlignment="Center"/>
                </StackPanel>
                <StackPanel Orientation="Horizontal" HorizontalAlignment="Right">
                    <TextBlock Text="实时调速:" FontSize="11.5" Foreground="#94A3B8" VerticalAlignment="Center" Margin="0,0,6,0"/>
                    <Border Background="#0F172A" BorderBrush="#1E293B" BorderThickness="1" CornerRadius="7" Padding="2">
                        <StackPanel Orientation="Horizontal">
                            <Button x:Name="BtnTuneGame"     Style="{StaticResource TuneBtn}" Content="游戏优先" ToolTip="留 3.5 GB 内存 · 上限 8 路 · cl.exe 降优先级并留 2 核给游戏"/>
                            <Button x:Name="BtnTuneBalanced" Style="{StaticResource TuneBtn}" Content="自动平衡" ToolTip="留 2.0 GB 内存 · UBA 动态冲 14 路 · cl.exe BelowNormal 全核"/>
                            <Button x:Name="BtnTuneTurbo"    Style="{StaticResource TuneBtn}" Content="极速吃满" ToolTip="留 1.5 GB 防抖垫 · UBA 动态冲 16 路 · cl.exe Normal 全核拉满"/>
                        </StackPanel>
                    </Border>
                </StackPanel>
                <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,4,0,0">
                    <CheckBox x:Name="AutoFailFastCheck" Content="见错自动早停" IsChecked="True" Foreground="#CBD5E1" VerticalAlignment="Center" Margin="0,0,10,0" FontSize="11.5"
                              ToolTip="开启后检测到首个 C++/UHT 编译错误，等待 4 秒收齐报错上下文即优雅中止本轮并回传报错给会话修复（可覆盖 -CollectAllErrors）"/>
                    <Button x:Name="BtnAbortBuild" Style="{StaticResource AbortBtn}" Content="提前中止本轮" IsEnabled="False"
                            ToolTip="向 V4.2 构建入口发送协作中止信号：优雅停止本轮 UBT 子进程并释放队列锁，原正式 DLL 完好，发起会话立刻收到报错去修"/>
                </StackPanel>
                <TextBlock x:Name="TuningHintText" Text="下批预计: -- 路 · cl 热控就绪" FontSize="10.8" Foreground="#64748B" HorizontalAlignment="Right" Margin="0,3,0,0"/>
            </StackPanel>
        </Grid>

        <!-- 6 阶段胶囊 -->
        <Border Grid.Row="1" Style="{StaticResource Card}" Margin="0,0,0,10" Padding="12,10">
            <UniformGrid Columns="6">
                <Border x:Name="PillQueue" CornerRadius="6" Padding="6,6" Margin="0,0,4,0" Background="#1E293B">
                    <TextBlock x:Name="TxtQueue" Text="0. 排队/快照" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillUht" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtUht" Text="1. UHT 反射" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillCompile" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtCompile" Text="2. C++ 编译" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillLink" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtLink" Text="3. 链接 DLL" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillVerify" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtVerify" Text="4. V4.2 核验" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillPublish" CornerRadius="6" Padding="6,6" Margin="4,0,0,0" Background="#1E293B">
                    <TextBlock x:Name="TxtPublish" Text="5. 双槽发布" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
            </UniformGrid>
        </Border>

        <!-- 主进度卡片 -->
        <Border Grid.Row="2" Style="{StaticResource Card}" Margin="0,0,0,10">
            <StackPanel>
                <Grid Margin="0,0,0,8">
                    <Grid.ColumnDefinitions>
                        <ColumnDefinition Width="*"/>
                        <ColumnDefinition Width="Auto"/>
                    </Grid.ColumnDefinitions>
                    <StackPanel Orientation="Horizontal" VerticalAlignment="Bottom">
                        <TextBlock x:Name="BigPercentText" Text="0.0%" FontSize="30" FontWeight="Bold" Foreground="#38BDF8"/>
                        <TextBlock x:Name="ActionCountText" Text="等待进度..." FontSize="14" Foreground="#CBD5E1" VerticalAlignment="Bottom" Margin="14,0,0,5"/>
                    </StackPanel>
                    <TextBlock x:Name="ModeText" Grid.Column="1" Text="检测中..." FontSize="12" Foreground="#94A3B8" VerticalAlignment="Bottom" Margin="0,0,0,5"/>
                </Grid>
                <Grid Height="18">
                    <Border Background="#0F172A" CornerRadius="9" BorderBrush="#1E293B" BorderThickness="1"/>
                    <ProgressBar x:Name="MainProgressBar" Minimum="0" Maximum="100" Value="0" Height="16" Margin="1"
                                 Background="Transparent" BorderThickness="0" Foreground="#38BDF8"/>
                </Grid>
                <TextBlock x:Name="ActivityText" Text="当前活动：等待读取..." FontSize="12" Foreground="#94A3B8" Margin="0,8,0,0" TextTrimming="CharacterEllipsis"/>
            </StackPanel>
        </Border>

        <!-- 4 指标卡片 -->
        <UniformGrid Grid.Row="3" Columns="4" Margin="0,0,0,10">
            <Border Style="{StaticResource Card}" Margin="0,0,8,0">
                <StackPanel>
                    <TextBlock Text="本批已用 / 预计状态" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="ElapsedText" Text="--" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC" Margin="0,4,0,2"/>
                    <TextBlock x:Name="EtaText" Text="预计剩余: --" FontSize="11.5" Foreground="#38BDF8" TextTrimming="CharacterEllipsis"/>
                </StackPanel>
            </Border>
            <Border Style="{StaticResource Card}" Margin="0,0,8,0">
                <StackPanel>
                    <TextBlock Text="编译速率 / 工具链并发" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="SpeedText" Text="0 动作/分" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC" Margin="0,4,0,2"/>
                    <TextBlock x:Name="SpeedSubText" Text="cl: 0 · link: 0 · 0 路" FontSize="11.5" Foreground="#94A3B8" TextTrimming="CharacterEllipsis"/>
                </StackPanel>
            </Border>
            <Border Style="{StaticResource Card}" Margin="0,0,8,0">
                <StackPanel>
                    <TextBlock Text="系统可用内存 / 编译器占用" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="MemText" Text="-- GB 可用" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC" Margin="0,4,0,2"/>
                    <TextBlock x:Name="CommitText" Text="Commit 余 -- GB · 工具链 0 GB" FontSize="11.5" Foreground="#94A3B8" TextTrimming="CharacterEllipsis"/>
                </StackPanel>
            </Border>
            <Border x:Name="HealthCard" Style="{StaticResource Card}">
                <StackPanel>
                    <TextBlock Text="编译健康度 / 报错门禁" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="ErrorSummaryText" Text="0 错 / 0 警告" FontSize="20" FontWeight="Bold" Foreground="#22C55E" Margin="0,4,0,2"/>
                    <TextBlock x:Name="HealthSubText" Text="放行门禁正常" FontSize="11.5" Foreground="#94A3B8" TextTrimming="CharacterEllipsis"/>
                </StackPanel>
            </Border>
        </UniformGrid>

        <!-- 中部双栏（队列+近期回执 / 报错精要+门禁） + 下部实时编译日志 -->
        <Grid Grid.Row="4" Margin="0,0,0,10">
            <Grid.RowDefinitions>
                <RowDefinition Height="195"/>
                <RowDefinition Height="8"/>
                <RowDefinition Height="*"/>
            </Grid.RowDefinitions>

            <Grid Grid.Row="0">
                <Grid.ColumnDefinitions>
                    <ColumnDefinition Width="1.05*"/>
                    <ColumnDefinition Width="8"/>
                    <ColumnDefinition Width="1*"/>
                </Grid.ColumnDefinitions>

                <Border Grid.Column="0" Style="{StaticResource Card}" Padding="12,8">
                    <DockPanel>
                        <TextBlock DockPanel.Dock="Top" Text="V4.2 实时队列 &amp; 近期编译回执（区分实链 / 零动作 / 合批 / 复用）"
                                   FontSize="12" FontWeight="SemiBold" Foreground="#CBD5E1" Margin="0,0,0,6"/>
                        <TextBox x:Name="QueueBox" IsReadOnly="True" Background="#0B1120" Foreground="#CBD5E1"
                                 BorderBrush="#1E293B" BorderThickness="1" FontFamily="Consolas, Microsoft YaHei UI" FontSize="11.2"
                                 VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Auto" Padding="6"
                                 Text="正在读取 V4.2 队列..."/>
                    </DockPanel>
                </Border>

                <Border Grid.Column="2" Style="{StaticResource Card}" Padding="12,8">
                    <DockPanel>
                        <TextBlock x:Name="AlertHeaderText" DockPanel.Dock="Top" Text="编译报错精要 / 正式 DLL 门禁（自动还原 MSVC 中文）"
                                   FontSize="12" FontWeight="SemiBold" Foreground="#CBD5E1" Margin="0,0,0,6"/>
                        <TextBox x:Name="AlertBox" IsReadOnly="True" Background="#0B1120" Foreground="#4ADE80"
                                 BorderBrush="#1E293B" BorderThickness="1" FontFamily="Consolas, Microsoft YaHei UI" FontSize="11.2"
                                 VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Auto" Padding="6"
                                 Text="目前 0 报错，正式门禁健康。"/>
                    </DockPanel>
                </Border>
            </Grid>

            <Border Grid.Row="2" Style="{StaticResource Card}" Padding="12,8">
                <DockPanel>
                    <Grid DockPanel.Dock="Top" Margin="0,0,0,6">
                        <TextBlock Text="实时编译日志流（自动跟随当前/最近 build-*.log · 最新 50 行）" FontSize="12" FontWeight="SemiBold" Foreground="#CBD5E1"/>
                        <CheckBox x:Name="AutoScrollCheck" Content="自动滚底" IsChecked="True" HorizontalAlignment="Right"
                                  Foreground="#94A3B8" FontSize="11.5"/>
                    </Grid>
                    <TextBox x:Name="LogBox" IsReadOnly="True" Background="#0B1120" Foreground="#CBD5E1"
                             BorderBrush="#1E293B" BorderThickness="1" FontFamily="Consolas, Microsoft YaHei UI" FontSize="11.2"
                             VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Auto" Padding="6"
                             Text="正在连接最新 V4.2 编译日志..."/>
                </DockPanel>
            </Border>
        </Grid>

        <!-- 底部操作栏 -->
        <Grid Grid.Row="5">
            <Grid.ColumnDefinitions>
                <ColumnDefinition Width="*"/>
                <ColumnDefinition Width="Auto"/>
            </Grid.ColumnDefinitions>
            <StackPanel Orientation="Horizontal">
                <Button x:Name="BtnOpenLiveLog" Style="{StaticResource ActionBtn}" Content="打开当前编译日志"/>
                <Button x:Name="BtnCopyErrors"  Style="{StaticResource ActionBtn}" Content="复制报错/状态摘要"/>
                <Button x:Name="BtnOpenLogDir"  Style="{StaticResource ActionBtn}" Content="打开编译日志目录"/>
                <Button x:Name="BtnOpenQueue"   Style="{StaticResource ActionBtn}" Content="打开 V4.2 队列目录"/>
                <Button x:Name="BtnRefreshNow"  Style="{StaticResource ActionBtn}" Content="立即刷新"/>
            </StackPanel>
            <TextBlock x:Name="FooterLogPath" Grid.Column="1" Text="" FontSize="11" Foreground="#64748B" VerticalAlignment="Center" MaxWidth="360" TextTrimming="CharacterEllipsis"/>
        </Grid>
    </Grid>
</Window>
'@

$reader = New-Object System.Xml.XmlNodeReader $xaml
$window = [Windows.Markup.XamlReader]::Load($reader)

$ui = @{}
foreach ($name in @(
    'StatusBadge','StatusText','TargetBadge','TargetText','SubHeaderText','ReleaseStatusText','TopMostCheck','LastRefreshText',
    'BtnTuneGame','BtnTuneBalanced','BtnTuneTurbo','AutoFailFastCheck','BtnAbortBuild','TuningHintText',
    'PillQueue','TxtQueue','PillUht','TxtUht','PillCompile','TxtCompile','PillLink','TxtLink','PillVerify','TxtVerify','PillPublish','TxtPublish',
    'BigPercentText','ActionCountText','ModeText','MainProgressBar','ActivityText',
    'ElapsedText','EtaText','SpeedText','SpeedSubText','MemText','CommitText',
    'HealthCard','ErrorSummaryText','HealthSubText',
    'QueueBox','AlertHeaderText','AlertBox','AutoScrollCheck','LogBox',
    'BtnOpenLiveLog','BtnCopyErrors','BtnOpenLogDir','BtnOpenQueue','BtnRefreshNow','FooterLogPath'
)) {
    $ui[$name] = $window.FindName($name)
}

function Brush([string]$Hex) {
    return (New-Object System.Windows.Media.BrushConverter).ConvertFromString($Hex)
}

function Set-StagePill($Border, $TextBlock, [string]$Label, [string]$StageState) {
    switch ($StageState) {
        'Done'    { $Border.Background = Brush '#14532D'; $TextBlock.Foreground = Brush '#86EFAC'; $TextBlock.Text = "✓ $Label" }
        'Active'  { $Border.Background = Brush '#0C4A6E'; $TextBlock.Foreground = Brush '#38BDF8'; $TextBlock.Text = "▶ $Label" }
        'Skipped' { $Border.Background = Brush '#1E293B'; $TextBlock.Foreground = Brush '#94A3B8'; $TextBlock.Text = "↷ $Label" }
        'Failed'  { $Border.Background = Brush '#7F1D1D'; $TextBlock.Foreground = Brush '#FCA5A5'; $TextBlock.Text = "✕ $Label" }
        default   { $Border.Background = Brush '#1E293B'; $TextBlock.Foreground = Brush '#64748B'; $TextBlock.Text = $Label }
    }
}

function Update-TuningVisuals {
    $mode = $script:State.TuningMode
    $prof = Get-TuningProfile $mode
    $script:State.EstNextWorkers = Estimate-NextBatchWorkers $mode $script:State.AvailRamGB $script:State.AvailCommitGB

    foreach ($pair in @(
        @{ Key='Game';     Btn=$ui['BtnTuneGame'];     Bg='#115E59'; Fg='#5EEAD4'; Bd='#14B8A6' },
        @{ Key='Balanced'; Btn=$ui['BtnTuneBalanced']; Bg='#0C4A6E'; Fg='#38BDF8'; Bd='#38BDF8' },
        @{ Key='Turbo';    Btn=$ui['BtnTuneTurbo'];    Bg='#7C2D12'; Fg='#FDBA74'; Bd='#F97316' }
    )) {
        if ($mode -eq $pair.Key) {
            $pair.Btn.Background  = Brush $pair.Bg
            $pair.Btn.Foreground  = Brush $pair.Fg
            $pair.Btn.BorderBrush = Brush $pair.Bd
        } else {
            $pair.Btn.Background  = Brush 'Transparent'
            $pair.Btn.Foreground  = Brush '#94A3B8'
            $pair.Btn.BorderBrush = Brush 'Transparent'
        }
    }

    $coreInfo = if ($prof.ReserveCores -gt 0 -and [Environment]::ProcessorCount -ge 6) {
        "留$($prof.ReserveCores)核"
    } else { '全核' }
    $clNote = if ($script:State.TunedClCount -gt 0) {
        "热控 $($script:State.TunedClCount) 个 cl($($prof.Priority)/$coreInfo)"
    } else {
        "cl策略: $($prof.Priority)/$coreInfo"
    }
    $ffNote = if ($script:State.AutoFailFast) { "早停:开($($script:State.FailFastGraceSeconds)s)" } else { '早停:关' }
    $ui['TuningHintText'].Text = ("下批预计 {0} 路 · {1} · {2}" -f $script:State.EstNextWorkers, $clNote, $ffNote)

    $script:SuppressUiEv = $true
    try {
        if ($ui['AutoFailFastCheck'].IsChecked -ne [bool]$script:State.AutoFailFast) {
            $ui['AutoFailFastCheck'].IsChecked = [bool]$script:State.AutoFailFast
        }
    } finally { $script:SuppressUiEv = $false }

    $canAbort = Can-AbortCurrentBuild
    $btn = $ui['BtnAbortBuild']
    if ($script:State.CancelPending) {
        $btn.IsEnabled   = $false
        $btn.Content     = '中止信号已发出...'
        $btn.Background  = Brush '#78350F'
        $btn.Foreground  = Brush '#FDE68A'
        $btn.BorderBrush = Brush '#F59E0B'
    } elseif ($canAbort -and $script:State.ErrorCount -gt 0) {
        $btn.IsEnabled   = $true
        $btn.Content     = "⚡ 报错中止本轮 ($($script:State.ErrorCount)错)"
        $btn.Background  = Brush '#991B1B'
        $btn.Foreground  = Brush '#FEE2E2'
        $btn.BorderBrush = Brush '#EF4444'
    } elseif ($canAbort) {
        $btn.IsEnabled   = $true
        $btn.Content     = '提前中止本轮'
        $btn.Background  = Brush '#334155'
        $btn.Foreground  = Brush '#F1F5F9'
        $btn.BorderBrush = Brush '#64748B'
    } else {
        $btn.IsEnabled   = $false
        $btn.Content     = if ($script:State.RunKind -eq 'PUBLISH') { '发布中不可中止' } else { '提前中止本轮' }
        $btn.Background  = Brush '#1E293B'
        $btn.Foreground  = Brush '#64748B'
        $btn.BorderBrush = Brush '#334155'
    }
}

$refreshUi = {
    Update-BuildState
    $tcfg = Read-TuningConfig
    $script:State.TuningMode           = $tcfg.Mode
    $script:State.AutoFailFast         = $tcfg.AutoFailFast
    $script:State.FailFastGraceSeconds = $tcfg.FailFastGraceSeconds
    Update-CancelPendingState
    $script:State.TunedClCount = Apply-LiveCompilerTuning $script:State.TuningMode
    Update-TuningVisuals
    $m = Get-SpeedAndEta
    $prog = Compute-DisplayProgress
    $st = $script:State
    $ui['LastRefreshText'].Text = '刷新: ' + (Get-Date -Format 'HH:mm:ss')

    if ($st.BadgeText) {
        $ui['TargetBadge'].Visibility = 'Visible'
        $ui['TargetText'].Text = $st.BadgeText
    } else {
        $ui['TargetBadge'].Visibility = 'Collapsed'
    }

    switch ($st.RunKind) {
        'COMPILE'    { $ui['StatusBadge'].Background = Brush '#0C4A6E'; $ui['StatusText'].Foreground = Brush '#38BDF8'; $ui['StatusText'].Text = 'C++ 编译中'; $ui['MainProgressBar'].Foreground = Brush '#38BDF8' }
        'LINK'       { $ui['StatusBadge'].Background = Brush '#1E3A8A'; $ui['StatusText'].Foreground = Brush '#93C5FD'; $ui['StatusText'].Text = '链接 DLL 中'; $ui['MainProgressBar'].Foreground = Brush '#60A5FA' }
        'UHT'        { $ui['StatusBadge'].Background = Brush '#3B0764'; $ui['StatusText'].Foreground = Brush '#D8B4FE'; $ui['StatusText'].Text = 'UHT 反射中'; $ui['MainProgressBar'].Foreground = Brush '#C084FC' }
        'PREPARE'    { $ui['StatusBadge'].Background = Brush '#1E3A8A'; $ui['StatusText'].Foreground = Brush '#93C5FD'; $ui['StatusText'].Text = '源同步/预检'; $ui['MainProgressBar'].Foreground = Brush '#38BDF8' }
        'VERIFY'     { $ui['StatusBadge'].Background = Brush '#115E59'; $ui['StatusText'].Foreground = Brush '#5EEAD4'; $ui['StatusText'].Text = 'V4.2 布局核验'; $ui['MainProgressBar'].Foreground = Brush '#2DD4BF' }
        'PUBLISH'    { $ui['StatusBadge'].Background = Brush '#115E59'; $ui['StatusText'].Foreground = Brush '#5EEAD4'; $ui['StatusText'].Text = '双槽发布中'; $ui['MainProgressBar'].Foreground = Brush '#2DD4BF' }
        'QUEUE_WAIT' { $ui['StatusBadge'].Background = Brush '#78350F'; $ui['StatusText'].Foreground = Brush '#FCD34D'; $ui['StatusText'].Text = 'V4.2 排队等待'; $ui['MainProgressBar'].Foreground = Brush '#F59E0B' }
        'OTHER_TASK' { $ui['StatusBadge'].Background = Brush '#312E81'; $ui['StatusText'].Foreground = Brush '#C7D2FE'; $ui['StatusText'].Text = '其他 V4.2 任务'; $ui['MainProgressBar'].Foreground = Brush '#818CF8' }
        'SUCCEEDED'  { $ui['StatusBadge'].Background = Brush '#14532D'; $ui['StatusText'].Foreground = Brush '#86EFAC'; $ui['StatusText'].Text = '实链成功 · 已发布'; $ui['MainProgressBar'].Foreground = Brush '#22C55E' }
        'UP_TO_DATE' { $ui['StatusBadge'].Background = Brush '#14532D'; $ui['StatusText'].Foreground = Brush '#86EFAC'; $ui['StatusText'].Text = '零动作 · 最新'; $ui['MainProgressBar'].Foreground = Brush '#22C55E' }
        'REUSED'     { $ui['StatusBadge'].Background = Brush '#14532D'; $ui['StatusText'].Foreground = Brush '#86EFAC'; $ui['StatusText'].Text = '命中复用 · 已放行'; $ui['MainProgressBar'].Foreground = Brush '#22C55E' }
        'DRIFT'      { $ui['StatusBadge'].Background = Brush '#78350F'; $ui['StatusText'].Foreground = Brush '#FCD34D'; $ui['StatusText'].Text = '输入漂移 · 待续接'; $ui['MainProgressBar'].Foreground = Brush '#F59E0B' }
        'FAILED'     { $ui['StatusBadge'].Background = Brush '#7F1D1D'; $ui['StatusText'].Foreground = Brush '#FCA5A5'; $ui['StatusText'].Text = '编译失败'; $ui['MainProgressBar'].Foreground = Brush '#EF4444' }
        default      { $ui['StatusBadge'].Background = Brush '#1E293B'; $ui['StatusText'].Foreground = Brush '#94A3B8'; $ui['StatusText'].Text = '空闲'; $ui['MainProgressBar'].Foreground = Brush '#38BDF8' }
    }

    $lastWriteStr = if ($st.LastLogWrite) { $st.LastLogWrite.ToString('HH:mm:ss') } else { '--' }
    $procInfo = if ($st.UbtPid -gt 0) {
        "UBT PID $($st.UbtPid) · cl $($st.CompilerCount) · link $($st.LinkerCount)"
    } elseif ($st.CompilerCount -gt 0 -or $st.LinkerCount -gt 0 -or $st.UhtCount -gt 0) {
        "活跃工具链 · cl $($st.CompilerCount) · link $($st.LinkerCount) · uht $($st.UhtCount)"
    } elseif ($st.EditorCount -gt 0 -or $st.CmdCount -gt 0) {
        "Editor $($st.EditorCount) · Cmd $($st.CmdCount)"
    } else {
        '无活跃 UBT/编译器进程'
    }
    $ui['SubHeaderText'].Text = "$procInfo · 批次 #$((Short-BatchId $st.TrackedBatchId)) · 日志写入 $lastWriteStr · 不锁日志"

    $dllTime = if ($st.DllWriteTime) { $st.DllWriteTime.ToString('MM-dd HH:mm:ss') } else { '--' }
    $slotDisp = if ($st.ActiveSlot) { $st.ActiveSlot } else { '--' }
    $ui['ReleaseStatusText'].Text = ("正式门禁: {0} · 槽位 {1} · DLL {2} ({3:F1} MiB) · V4.2 队列: {4} 运行 / {5} 等待" -f $st.ReleaseStatus, $slotDisp, $dllTime, $st.DllSizeMiB, $st.RunningBatches.Count, $st.QueuedTickets.Count)

    Set-StagePill $ui['PillQueue']   $ui['TxtQueue']   '0. 排队/快照' $st.StageQueue
    Set-StagePill $ui['PillUht']     $ui['TxtUht']     '1. UHT 反射'  $st.StageUht
    Set-StagePill $ui['PillCompile'] $ui['TxtCompile'] '2. C++ 编译'  $st.StageCompile
    Set-StagePill $ui['PillLink']    $ui['TxtLink']    '3. 链接 DLL'  $st.StageLink
    Set-StagePill $ui['PillVerify']  $ui['TxtVerify']  '4. V4.2 核验' $st.StageVerify
    Set-StagePill $ui['PillPublish'] $ui['TxtPublish'] '5. 双槽发布'  $st.StagePublish

    $ui['MainProgressBar'].IsIndeterminate = [bool]$prog.Indeterminate
    if (-not $prog.Indeterminate) {
        $ui['MainProgressBar'].Value = $prog.Percent
        $ui['BigPercentText'].Text = ('{0:F1}%' -f $prog.Percent)
    } else {
        $ui['BigPercentText'].Text = '进行中'
    }
    $ui['ActionCountText'].Text = $prog.CountText
    $ui['ModeText'].Text = $st.ModeLabel
    $ui['ActivityText'].Text = '当前活动：' + $st.CurrentActivity

    $ui['ElapsedText'].Text = $m.Elapsed
    $ui['EtaText'].Text = $m.EtaText
    $ui['SpeedText'].Text = ('{0:F1} 动作/分' -f $m.RatePerMin)
    $cpuPart = if ($st.ResCpuPct -ge 0) { " · CPU $($st.ResCpuPct)%" } else { '' }
    $wPart = if ($st.BatchWorkers -gt 0) { " · $($st.BatchWorkers) 路" } else { '' }
    $ui['SpeedSubText'].Text = ("cl: {0} · link: {1}{2}{3}" -f $st.CompilerCount, $st.LinkerCount, $wPart, $cpuPart)

    $ui['MemText'].Text = ('{0:F1} GB 可用' -f $st.AvailRamGB)
    $ui['CommitText'].Text = ('Commit 余 {0:F1} GB · 工具链占 {1:F2} GB' -f $st.AvailCommitGB, $st.ToolchainMemGB)

    $ui['ErrorSummaryText'].Text = ("{0} 错 / {1} 警告" -f $st.ErrorCount, $st.WarningCount)
    if ($st.ErrorCount -gt 0 -or $st.RunKind -eq 'FAILED') {
        $ui['ErrorSummaryText'].Foreground = Brush '#F87171'
        $ui['HealthCard'].BorderBrush      = Brush '#EF4444'
        $ui['HealthSubText'].Text          = '存在编译报错 · 原正式 DLL 已保护'
    } elseif ($st.RunKind -eq 'DRIFT' -or $st.LinkFallbackWarn) {
        $ui['ErrorSummaryText'].Foreground = Brush '#FBBF24'
        $ui['HealthCard'].BorderBrush      = Brush '#F59E0B'
        $ui['HealthSubText'].Text          = if ($st.RunKind -eq 'DRIFT') { '检测到并发源码修改（InputsChanged）' } else { '检测到 LNK4076 增量链接回退' }
    } else {
        $ui['ErrorSummaryText'].Foreground = Brush '#4ADE80'
        $ui['HealthCard'].BorderBrush      = Brush '#1E293B'
        $ui['HealthSubText'].Text          = ("正式门禁: {0} · 槽位 {1}" -f $st.ReleaseStatus, $slotDisp)
    }

    $ui['QueueBox'].Text = Build-QueueAndRecentText

    $ui['AlertBox'].Text = Build-ErrorOrReleaseText
    if ($st.ErrorCount -gt 0 -or $st.RunKind -eq 'FAILED') {
        $ui['AlertBox'].Foreground = Brush '#FCA5A5'
    } elseif ($st.RunKind -eq 'DRIFT') {
        $ui['AlertBox'].Foreground = Brush '#FDE68A'
    } else {
        $ui['AlertBox'].Foreground = Brush '#4ADE80'
    }

    if ($st.TailLines.Count -gt 0) {
        $ui['LogBox'].Text = ($st.TailLines -join "`r`n")
        if ($ui['AutoScrollCheck'].IsChecked) {
            $ui['LogBox'].ScrollToEnd()
        }
    } else {
        $ui['LogBox'].Text = if ($st.IsActive) { '等待 UBT 写入日志...' } else { '无关联编译日志可展示。' }
    }
    $ui['FooterLogPath'].Text = if ($st.PrimaryLogPath) { $st.PrimaryLogPath } else { '' }
}

$ui['TopMostCheck'].Add_Checked({ $window.Topmost = $true })
$ui['TopMostCheck'].Add_Unchecked({ $window.Topmost = $false })
$ui['BtnTuneGame'].Add_Click({
    Write-TuningConfig 'Game' ([bool]$script:State.AutoFailFast) ([int]$script:State.FailFastGraceSeconds)
    $script:State.TuningMode = 'Game'
    $script:State.TunedClCount = Apply-LiveCompilerTuning 'Game'
    Update-TuningVisuals
})
$ui['BtnTuneBalanced'].Add_Click({
    Write-TuningConfig 'Balanced' ([bool]$script:State.AutoFailFast) ([int]$script:State.FailFastGraceSeconds)
    $script:State.TuningMode = 'Balanced'
    $script:State.TunedClCount = Apply-LiveCompilerTuning 'Balanced'
    Update-TuningVisuals
})
$ui['BtnTuneTurbo'].Add_Click({
    Write-TuningConfig 'Turbo' ([bool]$script:State.AutoFailFast) ([int]$script:State.FailFastGraceSeconds)
    $script:State.TuningMode = 'Turbo'
    $script:State.TunedClCount = Apply-LiveCompilerTuning 'Turbo'
    Update-TuningVisuals
})
$ui['AutoFailFastCheck'].Add_Checked({
    if ($script:SuppressUiEv) { return }
    $script:State.AutoFailFast = $true
    Write-TuningConfig $script:State.TuningMode $true ([int]$script:State.FailFastGraceSeconds)
    Update-TuningVisuals
})
$ui['AutoFailFastCheck'].Add_Unchecked({
    if ($script:SuppressUiEv) { return }
    $script:State.AutoFailFast = $false
    Write-TuningConfig $script:State.TuningMode $false ([int]$script:State.FailFastGraceSeconds)
    Update-TuningVisuals
})
$ui['BtnAbortBuild'].Add_Click({
    if (-not (Can-AbortCurrentBuild)) { return }
    $st = $script:State
    $shortId = Short-BatchId $st.TrackedBatchId
    $msg = if ($st.ErrorCount -gt 0) {
        "当前批次 #$shortId 已检测到 $($st.ErrorCount) 处编译报错（进度 $($st.DoneActions)/$($st.TotalActions)）。`r`n`r`n确认提前中止本轮编译吗？`r`n• 原正式 DLL 已受 V4.2 保护，不会被破坏`r`n• 中止前编好的有效 .obj 下轮会自动复用`r`n• 发起编译的会话将立刻收到完整报错并开始排查修复"
    } else {
        "当前批次 #$shortId 尚未检测到编译报错（进度 $($st.DoneActions)/$($st.TotalActions)）。`r`n`r`n确定要提前中止本轮编译并释放队列锁吗？"
    }
    $ans = [System.Windows.MessageBox]::Show($window, $msg, '确认提前中止编译', [System.Windows.MessageBoxButton]::YesNo, [System.Windows.MessageBoxImage]::Warning)
    if ($ans -eq [System.Windows.MessageBoxResult]::Yes) {
        $reason = if ($st.ErrorCount -gt 0) { "用户在监视器发现 $($st.ErrorCount) 处报错后主动中止本轮编译" } else { '用户在监视器主动中止本轮编译' }
        if (Write-BuildCancelRequest $st.TrackedBatchId $reason ([int]$st.ErrorCount)) {
            $script:State.CancelPending      = $true
            $script:State.CancelPendingBatch = $st.TrackedBatchId
            Update-TuningVisuals
        }
    }
})
$ui['BtnRefreshNow'].Add_Click({ & $refreshUi })
$ui['BtnOpenLiveLog'].Add_Click({
    $p = $script:State.PrimaryLogPath
    if ($p -and [IO.File]::Exists($p)) { Start-Process notepad.exe -ArgumentList "`"$p`"" }
})
$ui['BtnCopyErrors'].Add_Click({
    try {
        $txt = Build-ErrorOrReleaseText
        if ($script:State.PrimaryLogPath) { $txt += "`r`n日志: $($script:State.PrimaryLogPath)" }
        [System.Windows.Clipboard]::SetText($txt)
        $ui['BtnCopyErrors'].Content = '已复制到剪贴板 ✓'
    } catch {}
})
$ui['BtnOpenLogDir'].Add_Click({
    if ([IO.Directory]::Exists($script:DevBuildDir)) { Start-Process explorer.exe -ArgumentList "`"$($script:DevBuildDir)`"" }
})
$ui['BtnOpenQueue'].Add_Click({
    if ([IO.Directory]::Exists($script:QueueDir)) { Start-Process explorer.exe -ArgumentList "`"$($script:QueueDir)`"" }
})

$timer = New-Object System.Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromMilliseconds([Math]::Max(500, $RefreshMs))
$timer.Add_Tick({
    $ui['BtnCopyErrors'].Content = '复制报错/状态摘要'
    & $refreshUi
})
$window.Add_Loaded({ & $refreshUi; $timer.Start() })
$window.Add_Closed({ $timer.Stop() })

try {
    [void]$window.ShowDialog()
} catch {
    try {
        $errFile = Join-Path $script:LegacyBuildDir 'watch-build-error.log'
        $msg = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $($_.Exception.ToString())`r`n"
        [IO.File]::AppendAllText($errFile, $msg, [Text.Encoding]::UTF8)
    } catch {}
}
