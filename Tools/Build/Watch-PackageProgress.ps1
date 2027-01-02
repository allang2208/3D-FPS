# FPSGAME 实时打包进度监视器 V3（纯只读 WPF 界面，零锁定日志、零干扰 UE/UAT/V4.2）
# 覆盖全链路：QA前置检查/归档复核 -> V4.2排队/预编Editor -> UAT Build(含Code-Only) -> Cook -> Stage -> Pak/IoStore -> Archive/Reuse导出/签名/历史归档/补丁
# 用法：双击同目录 Watch-PackageProgress.cmd，或运行：
#   powershell -NoProfile -STA -ExecutionPolicy Bypass -File Tools\Build\Watch-PackageProgress.ps1
# 无头校验模式：追加 -Snapshot

param(
    [string]$ProjectRoot = '',
    [string]$EngineRoot = 'E:\Program Files (x86)\UE_5.8',
    [string]$QARoot = 'F:\FPSGAMEData\Builds\QA',
    [string]$HistoryRoot = 'Y:\备份\FPSGAME_QA_History',
    [int]$RefreshMs = 2000,
    [switch]$Snapshot
)

$ErrorActionPreference = 'SilentlyContinue'
if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
}

$script:UatLogDir     = Join-Path $env:APPDATA 'Unreal Engine\AutomationTool\Logs\E+Program+Files+(x86)+UE_5.8'
$script:UatMainLog    = Join-Path $script:UatLogDir 'Log.txt'
$script:ProjectBpDir  = Join-Path $ProjectRoot 'Saved\BuildPackage'
$script:DevBuildDir   = Join-Path $ProjectRoot 'Work\V4\Dev\Saved\BuildEditor'
$script:QueueDir      = Join-Path $ProjectRoot 'Saved\BuildEditor\QueueV2'
$script:QACodeDir     = Join-Path $ProjectRoot 'Work\QACodeBuild'
$script:SelfPid       = $PID

# --- 状态缓存（按字节偏移增量读取日志，绝不锁文件、绝不卡 UI） ---
$script:State = [ordered]@{
    PrimaryLogPath       = ''
    PrimaryLogCreatedUtc = [datetime]::MinValue
    PrimaryOffset        = [int64]0
    PrimaryLineBuf       = ''
    PrimaryKind          = 'UAT'   # UAT | UBT | AUX

    CookAuxLogPath       = ''
    CookAuxCreatedUtc    = [datetime]::MinValue
    CookAuxOffset        = [int64]0
    CookAuxLineBuf       = ''

    UatLogPath           = ''
    CookLogPath          = ''

    RunLabel             = ''
    RunKind              = 'IDLE'  # IDLE | QA_PREP | EDITOR_BUILD | QUEUE_WAIT | UAT_BUILD | UAT_COOK | UAT_STAGE | UAT_PAK | UAT_ARCHIVE | QA_EXPORT | QA_ARCHIVE | QA_PATCH
    IsCodeOnly           = $false
    IsReuseFrom          = $false

    BuildDone            = 0
    BuildTotal           = 0
    Cooked               = 0
    Remain               = 0
    Total                = 0
    OpenHandles          = 0
    VirtUsedMiB          = 0
    VirtAvailMiB         = 0
    RealErrors           = 0
    Warnings             = 0

    StagePrep            = 'Pending'
    StageBuild           = 'Pending'
    StageCook            = 'Pending'
    StageStage           = 'Pending'
    StagePak             = 'Pending'
    StageArchive         = 'Pending'

    UatExitCode          = $null
    BuildResult          = ''      # '' | SUCCESS | FAILED | MATERIAL_GATE
    CurrentActivity      = '等待检测打包或 QA 任务...'
    QueueSummary         = 'V4.2 队列：空闲'
    ArchiveDir           = ''
    CopyDoneBytes        = [int64]0
    CopyTotalBytes       = [int64]0
    LastCopyScan         = [datetime]::MinValue
    LastLogWrite         = $null

    MatFailures          = [ordered]@{}
    MatUniqueSet         = [ordered]@{}
    ErrorLines           = New-Object System.Collections.Generic.List[string]
    TailLines            = New-Object System.Collections.Generic.List[string]
    SpeedSamples         = New-Object System.Collections.Generic.List[object]
    BuildSpeedSamples    = New-Object System.Collections.Generic.List[object]
    CopySpeedSamples     = New-Object System.Collections.Generic.List[object]

    RunStartTime         = $null
    CookStartTime        = $null
    ProcessActive        = $false
    ActiveProcName       = ''
    ActiveProcPid        = 0
    ActiveProcMemGB      = 0.0
    CookerPid            = 0
    CookerMemGB          = 0.0
    UatPid               = 0
    UbtPid               = 0
    PakPid               = 0
    AuxPid               = 0
    ScwCount             = 0
    CompilerCount        = 0
    ModeLabel            = '检测中'
}

function Reset-LogMetrics {
    $script:State.PrimaryOffset        = [int64]0
    $script:State.PrimaryLineBuf       = ''
    $script:State.BuildDone            = 0
    $script:State.BuildTotal           = 0
    $script:State.Cooked               = 0
    $script:State.Remain               = 0
    $script:State.Total                = 0
    $script:State.OpenHandles          = 0
    $script:State.VirtUsedMiB          = 0
    $script:State.VirtAvailMiB         = 0
    $script:State.RealErrors           = 0
    $script:State.Warnings             = 0
    $script:State.StagePrep            = 'Pending'
    $script:State.StageBuild           = 'Pending'
    $script:State.StageCook            = 'Pending'
    $script:State.StageStage           = 'Pending'
    $script:State.StagePak             = 'Pending'
    $script:State.StageArchive         = 'Pending'
    $script:State.UatExitCode          = $null
    $script:State.BuildResult          = ''
    $script:State.MatFailures          = [ordered]@{}
    $script:State.MatUniqueSet         = [ordered]@{}
    $script:State.ErrorLines.Clear()
    $script:State.TailLines.Clear()
    $script:State.SpeedSamples.Clear()
    $script:State.BuildSpeedSamples.Clear()
    $script:State.CopySpeedSamples.Clear()
    $script:State.CopyDoneBytes        = [int64]0
    $script:State.CopyTotalBytes       = [int64]0
    $script:State.IsCodeOnly           = $false
}

function Reset-CookAuxState {
    $script:State.CookAuxOffset     = [int64]0
    $script:State.CookAuxLineBuf    = ''
    $script:State.CookAuxCreatedUtc = [datetime]::MinValue
}

function Read-SharedText([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return '' }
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

function Read-AppendedLines {
    param(
        [string]$Path,
        [ref]$Offset,
        [ref]$LineBuf,
        [int]$MaxBytes = 33554432
    )
    $outLines = New-Object System.Collections.Generic.List[string]
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return $outLines }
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
    $trimmed = $Line.Trim()
    if ($trimmed.Length -gt 240) { $trimmed = $trimmed.Substring(0, 240) + '...' }
    $script:State.TailLines.Add($trimmed)
    while ($script:State.TailLines.Count -gt 45) {
        $script:State.TailLines.RemoveAt(0)
    }
}

function Record-MaterialFailure([string]$Line) {
    $rhi = 'SM?'
    if ($Line -match 'PCD3D_SM6') { $rhi = 'SM6' }
    elseif ($Line -match 'PCD3D_SM5') { $rhi = 'SM5' }
    $mat = $Line
    if ($Line -match '\[AssetLog\]\s+[^:]*\\Content\\([^\s:]+\.uasset)') {
        $mat = '/Game/' + ($Matches[1] -replace '\\', '/' -replace '\.uasset$', '')
    } elseif ($Line -match 'Material\s+(/Game/\S+)') {
        $mat = ($Matches[1] -replace '\.[^/\.]+$', '')
    }
    $key = "$rhi|$mat"
    if (-not $script:State.MatFailures.Contains($key)) {
        $script:State.MatFailures[$key] = "[$rhi] $mat"
    }
    if (-not $script:State.MatUniqueSet.Contains($mat)) {
        $script:State.MatUniqueSet[$mat] = $mat
    }
}

function Parse-StreamLine([string]$Line, [bool]$IsCookAux = $false) {
    if ([string]::IsNullOrWhiteSpace($Line)) { return }

    if ($Line -match 'Cooked packages (\d+) Packages Remain (\d+) Total (\d+)') {
        $c = [int]$Matches[1]; $r = [int]$Matches[2]; $t = [int]$Matches[3]
        if ($c -ge $script:State.Cooked -or $script:State.Total -eq 0) {
            $script:State.Cooked = $c
            $script:State.Remain = $r
            $script:State.Total  = $t
        }
        if ($script:State.StageCook -ne 'Done') {
            $script:State.StagePrep = 'Done'
            $script:State.StageBuild = 'Done'
            $script:State.StageCook = 'Active'
        }
    } elseif ($Line -match 'Cook Diagnostics:\s*OpenFileHandles=(\d+),\s*VirtualMemory=(\d+)MiB,\s*VirtualMemoryAvailable=(\d+)MiB') {
        $script:State.OpenHandles  = [int]$Matches[1]
        $script:State.VirtUsedMiB  = [int]$Matches[2]
        $script:State.VirtAvailMiB = [int]$Matches[3]
    } elseif ($Line -match 'Failed to compile Material.*Default Material will be used in game') {
        Record-MaterialFailure $Line
    } elseif ($Line -match '\[(\d+)/(\d+)\]\s+(Compile|Link|WriteMetadata|Resource|Action)\b(.*)$') {
        $done = [int]$Matches[1]; $tot = [int]$Matches[2]
        if ($tot -gt 0) {
            $script:State.BuildDone  = $done
            $script:State.BuildTotal = $tot
            if ($script:State.StageBuild -ne 'Done') { $script:State.StageBuild = 'Active' }
            $act = ($Matches[3] + ' ' + $Matches[4].Trim()).Trim()
            if ($act.Length -gt 85) { $act = $act.Substring(0, 82) + '...' }
            $script:State.CurrentActivity = "编译 [$done/$tot] $act"
        }
    } elseif ($Line -match 'INCREMENTAL COOK|FULL COOK:') {
        if ($Line -match 'FULL COOK:') { $script:State.ModeLabel = '全量 Cook（Zen DDC 热缓存）' }
        elseif ($Line -match 'Iterative|Incremental') { $script:State.ModeLabel = '增量 Cook' }
    } elseif ($Line -match '-skipcook') {
        $script:State.IsCodeOnly = $true
    } elseif ($Line -match '\*{5,}\s*BUILD COMMAND STARTED') {
        $script:State.StagePrep  = 'Done'
        $script:State.StageBuild = 'Active'
        $script:State.CurrentActivity = 'UAT Build：编译游戏目标 (FPSGAME)...'
    } elseif ($Line -match '\*{5,}\s*BUILD COMMAND COMPLETED') {
        $script:State.StagePrep  = 'Done'
        $script:State.StageBuild = 'Done'
    } elseif ($Line -match '\*{5,}\s*COOK COMMAND STARTED') {
        $script:State.StagePrep  = 'Done'
        $script:State.StageBuild = 'Done'
        $script:State.StageCook  = 'Active'
    } elseif ($Line -match '\*{5,}\s*COOK COMMAND COMPLETED' -or $Line -match 'LogCook:\s*Display:\s*Done!') {
        $script:State.StageCook = 'Done'
        $script:State.Remain    = 0
    } elseif ($Line -match '\*{5,}\s*STAGE COMMAND STARTED') {
        $script:State.StagePrep  = 'Done'
        $script:State.StageBuild = 'Done'
        $script:State.StageCook  = 'Done'
        $script:State.StageStage = 'Active'
        $script:State.CurrentActivity = 'Stage：资源部署与分块准备中...'
    } elseif ($Line -match 'Running:.*UnrealPak|LogPakFile:|LogIoStore:') {
        if ($script:State.StageStage -eq 'Active' -or $script:State.StageCook -eq 'Done') {
            $script:State.StagePak = 'Active'
            $script:State.CurrentActivity = 'Pak / IoStore：分块压缩打包中...'
        }
    } elseif ($Line -match 'Took .* to run UnrealPak\.exe, ExitCode=0') {
        $script:State.StagePak = 'Done'
    } elseif ($Line -match '\*{5,}\s*STAGE COMMAND COMPLETED') {
        $script:State.StageStage = 'Done'
        $script:State.StagePak   = 'Done'
    } elseif ($Line -match '\*{5,}\s*PACKAGE COMMAND STARTED') {
        $script:State.StagePak = 'Active'
        $script:State.CurrentActivity = 'Pak / IoStore：分块压缩打包中...'
    } elseif ($Line -match '\*{5,}\s*PACKAGE COMMAND COMPLETED') {
        $script:State.StagePak = 'Done'
    } elseif ($Line -match '\*{5,}\s*ARCHIVE COMMAND STARTED') {
        $script:State.StagePrep = 'Done'; $script:State.StageBuild = 'Done'; $script:State.StageCook = 'Done'
        $script:State.StageStage = 'Done'; $script:State.StagePak = 'Done'
        $script:State.StageArchive = 'Active'
        $script:State.CurrentActivity = 'Archive：归档拷贝成品到输出目录...'
    } elseif ($Line -match 'SafeCopyFile\s+.*\s+([^\s]+\\Paks\\[^\s]+)') {
        $script:State.CurrentActivity = 'Archive 拷贝：' + [IO.Path]::GetFileName($Matches[1])
    } elseif ($Line -match '\*{5,}\s*ARCHIVE COMMAND COMPLETED') {
        $script:State.StageArchive = 'Done'
    } elseif ($Line -match 'BUILD SUCCESSFUL') {
        $script:State.StagePrep = 'Done'; $script:State.StageBuild = 'Done'
        if ($script:State.IsCodeOnly) {
            if ($script:State.StageCook -eq 'Pending')  { $script:State.StageCook  = 'Skipped' }
            if ($script:State.StageStage -eq 'Pending') { $script:State.StageStage = 'Skipped' }
            if ($script:State.StagePak -eq 'Pending')   { $script:State.StagePak   = 'Skipped' }
        } else {
            $script:State.StageCook = 'Done'; $script:State.StageStage = 'Done'; $script:State.StagePak = 'Done'
        }
        $script:State.BuildResult = 'SUCCESS'
        $script:State.CurrentActivity = 'UAT 执行成功（检查后续封包/签名与门禁）'
    } elseif ($Line -match 'BUILD FAILED') {
        $script:State.BuildResult = 'FAILED'
    } elseif ($Line -match 'AutomationTool exiting with ExitCode=(\d+)') {
        $script:State.UatExitCode = [int]$Matches[1]
        if ($script:State.UatExitCode -ne 0 -and -not $script:State.BuildResult) {
            $script:State.BuildResult = 'FAILED'
        }
    } elseif ($Line -match 'Result:\s*Succeeded') {
        if ($script:State.PrimaryKind -eq 'UBT') {
            $script:State.StageBuild = 'Done'
            $script:State.CurrentActivity = 'Editor 编译完成，等待 V4.2 校验发布...'
        }
    } elseif ($Line -match '-archivedirectory=([^\s"]+)') {
        $script:State.ArchiveDir = $Matches[1]
    } elseif ($Line -match 'Archiving to ([^\r\n]+)') {
        $script:State.ArchiveDir = $Matches[1].Trim()
    }

    if ($Line -match '(^|\s)(Log\w+:\s*Error:|Fatal error|Assertion failed|Ensure condition failed|error C\d{4}|error LNK\d{4}|error MSB\d{4})') {
        if ($Line -notmatch 'Warning/Error Summary|0 error\(s\)') {
            $script:State.RealErrors++
            if ($script:State.ErrorLines.Count -lt 80) {
                $clean = $Line.Trim()
                if ($clean.Length -gt 220) { $clean = $clean.Substring(0, 220) + '...' }
                $script:State.ErrorLines.Add($clean)
            }
        }
    } elseif ($Line -match ':\s*Warning:') {
        $script:State.Warnings++
    }

    if ($script:State.StageCook -eq 'Active' -and $Line -match '正在构建静态网格体(\S+)|Built static mesh \[[^\]]+\]\s+(\S+)|Building Skeletal Mesh\s+(\S+)|正在构建纹理TwoD：(\S+)|Missing cached shadermap for (\S+)') {
        $hit = ''
        for ($g = 1; $g -le 5; $g++) { if ($Matches[$g]) { $hit = $Matches[$g]; break } }
        if ($hit) {
            if ($hit.Length -gt 90) { $hit = '...' + $hit.Substring($hit.Length - 87) }
            $script:State.CurrentActivity = $hit
        }
    }

    if (-not $IsCookAux) {
        Add-TailLine $Line
    }
}

function Get-V42QueueSnapshot {
    $res = [ordered]@{
        RunningTickets = New-Object System.Collections.Generic.List[object]
        WaitingTickets = New-Object System.Collections.Generic.List[object]
        HasPackage     = $false
        HasQARelated   = $false
        ActiveLogHint  = ''
        Summary        = 'V4.2 队列：空闲'
    }
    $pendingDir = Join-Path $script:QueueDir 'Pending'
    $leaseDir   = Join-Path $script:QueueDir 'Leases'
    if (-not (Test-Path -LiteralPath $pendingDir)) { return $res }

    $files = Get-ChildItem -LiteralPath $pendingDir -Filter '*.json' -File | Sort-Object Name
    foreach ($f in $files) {
        $raw = Read-SharedText $f.FullName
        if (-not $raw) { continue }
        try {
            $obj = $raw | ConvertFrom-Json
            $id = [string]$obj.Id
            $livePath = Join-Path $leaseDir ($id + '.live')
            $isRunning = Test-Path -LiteralPath $livePath
            $item = [pscustomobject]@{
                Id      = $id
                Kind    = [string]$obj.Kind
                Label   = [string]$obj.Label
                Client  = [int]$obj.Client
                Running = $isRunning
            }
            if ($isRunning) { $res.RunningTickets.Add($item) } else { $res.WaitingTickets.Add($item) }
            if ($item.Kind -eq 'Package') { $res.HasPackage = $true; $res.HasQARelated = $true }
            if ($item.Label -match 'QA|QACodeBuild|BuildPackage|CookWarnings|fluids|repair|reload') {
                $res.HasQARelated = $true
            }
            if ($isRunning -and -not $res.ActiveLogHint) {
                if ($item.Label -match '([A-Za-z]:[\\/][^"\r\n]+\.log)') {
                    $res.ActiveLogHint = $Matches[1]
                } elseif ($item.Kind -eq 'Editor') {
                    $cand = Join-Path $script:DevBuildDir ("build-$id.log")
                    if (Test-Path -LiteralPath $cand) { $res.ActiveLogHint = $cand }
                }
            }
        } catch {}
    }

    $parts = New-Object System.Collections.Generic.List[string]
    if ($res.RunningTickets.Count -gt 0) {
        $rDesc = @($res.RunningTickets | ForEach-Object {
            $lbl = $_.Label
            if ($lbl.Length -gt 48) { $lbl = '...' + $lbl.Substring($lbl.Length - 45) }
            "$($_.Kind)($lbl)"
        }) -join ', '
        $parts.Add("执行中: $rDesc")
    }
    if ($res.WaitingTickets.Count -gt 0) {
        $wDesc = @($res.WaitingTickets | ForEach-Object { $_.Kind }) -join ','
        $parts.Add("排队 $($res.WaitingTickets.Count) 项($wDesc)")
    }
    if ($parts.Count -gt 0) {
        $res.Summary = 'V4.2 队列 · ' + ($parts -join ' | ')
    }
    return $res
}

function Get-LatestFileInDir([string]$Dir, [string]$Filter) {
    if (-not $Dir -or -not (Test-Path -LiteralPath $Dir)) { return $null }
    return (Get-ChildItem -LiteralPath $Dir -Filter $Filter -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1)
}

function Get-LatestQACodeLog {
    if (-not (Test-Path -LiteralPath $script:QACodeDir)) { return $null }
    $latestSub = Get-ChildItem -LiteralPath $script:QACodeDir -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latestSub) { return $null }
    return (Get-ChildItem -LiteralPath $latestSub.FullName -Filter '*.log' -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1)
}

function Measure-CopyProgress([string]$SrcDir, [string]$DstDir) {
    $now = Get-Date
    if (($now - $script:State.LastCopyScan).TotalSeconds -lt 4 -and $script:State.CopyTotalBytes -gt 0) {
        return
    }
    $script:State.LastCopyScan = $now
    try {
        if ((Test-Path -LiteralPath $SrcDir) -and (Test-Path -LiteralPath $DstDir)) {
            $src = (Get-ChildItem -LiteralPath $SrcDir -Recurse -File | Measure-Object Length -Sum).Sum
            $dst = (Get-ChildItem -LiteralPath $DstDir -Recurse -File | Measure-Object Length -Sum).Sum
            if ($null -ne $src -and $src -gt 0) {
                $script:State.CopyTotalBytes = [int64]$src
                $script:State.CopyDoneBytes  = if ($null -ne $dst) { [int64]$dst } else { [int64]0 }
            }
        }
    } catch {}
}

function Switch-PrimaryLog([string]$Path, [string]$Kind) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return }
    $item = Get-Item -LiteralPath $Path
    $needReset = ($Path -ne $script:State.PrimaryLogPath) -or
                 ($Kind -ne $script:State.PrimaryKind) -or
                 ($item.CreationTimeUtc -ne $script:State.PrimaryLogCreatedUtc) -or
                 ($item.Length -lt $script:State.PrimaryOffset)
    if ($needReset) {
        $script:State.PrimaryLogPath       = $Path
        $script:State.PrimaryLogCreatedUtc = $item.CreationTimeUtc
        $script:State.PrimaryKind          = $Kind
        Reset-LogMetrics
    }
    $lines = Read-AppendedLines -Path $Path -Offset ([ref]$script:State.PrimaryOffset) -LineBuf ([ref]$script:State.PrimaryLineBuf)
    foreach ($l in $lines) { Parse-StreamLine $l $false }
    $script:State.LastLogWrite = $item.LastWriteTime
}

function Update-PackagingState {
    # 1. 全链路进程扫描（纯只读）
    $cookerPid = 0; $cookerMem = 0.0; $cookStart = $null; $absLogFromProc = ''
    $uatPid = 0; $uatMem = 0.0; $uatStart = $null; $archFromProc = ''; $uatSkipCook = $false
    $ubtPid = 0; $ubtMem = 0.0; $ubtStart = $null; $ubtLog = ''; $ubtTarget = ''
    $pakPid = 0; $pakMem = 0.0
    $auxPid = 0; $auxMem = 0.0; $auxStart = $null; $auxName = ''; $auxLog = ''
    $patchPid = 0; $patchMem = 0.0; $patchStart = $null
    $orchKind = ''; $orchPid = 0; $orchMem = 0.0; $orchStart = $null; $orchLabel = ''; $orchDesc = ''
    $scw = 0; $compilers = 0

    try {
        $filter = "Name='UnrealEditor-Cmd.exe' OR Name='dotnet.exe' OR Name='ShaderCompileWorker.exe' OR Name='UnrealPak.exe' OR Name='powershell.exe' OR Name='pwsh.exe' OR Name='python.exe' OR Name='cl.exe' OR Name='link.exe' OR Name='hdiffz.exe' OR Name='hpatchz.exe'"
        $procs = Get-CimInstance Win32_Process -Filter $filter
        foreach ($p in $procs) {
            if ([int]$p.ProcessId -eq $script:SelfPid) { continue }
            $name = [string]$p.Name
            if ($name -eq 'ShaderCompileWorker.exe') { $scw++; continue }
            if ($name -eq 'cl.exe' -or $name -eq 'link.exe') { $compilers++; continue }
            $cmd = [string]$p.CommandLine
            if (-not $cmd) { continue }
            $memGB = [Math]::Round($p.WorkingSetSize / 1GB, 2)

            if ($name -eq 'UnrealEditor-Cmd.exe' -and $cmd -match 'FPSGAME') {
                if ($cmd -match '-run=Cook') {
                    $cookerPid = [int]$p.ProcessId
                    $cookerMem = $memGB
                    $cookStart = $p.CreationDate
                    if ($cmd -match '-abslog="([^"]+)"') { $absLogFromProc = $Matches[1] }
                    elseif ($cmd -match '-abslog=(\S+)') { $absLogFromProc = $Matches[1] }
                } elseif ($cmd -match 'Tools[\\/]Build[\\/]QA|QACodeBuild|CookWarnings|Confirm-FpsRuntimeMaps|check_plan_ue') {
                    $auxPid   = [int]$p.ProcessId
                    $auxMem   = $memGB
                    $auxStart = $p.CreationDate
                    if ($cmd -match '-script=([^\s"]+)') { $auxName = [IO.Path]::GetFileName($Matches[1]) }
                    else { $auxName = 'QA Commandlet' }
                    if ($cmd -match '-abslog="([^"]+)"') { $auxLog = $Matches[1] }
                    elseif ($cmd -match '-abslog=(\S+)') { $auxLog = $Matches[1] }
                }
            } elseif ($name -eq 'dotnet.exe' -and $cmd -match 'FPSGAME') {
                if ($cmd -match 'AutomationTool\.dll') {
                    $uatPid   = [int]$p.ProcessId
                    $uatMem   = $memGB
                    $uatStart = $p.CreationDate
                    if ($cmd -match '-archivedirectory="([^"]+)"') { $archFromProc = $Matches[1] }
                    elseif ($cmd -match '-archivedirectory=([^\s"]+)') { $archFromProc = $Matches[1] }
                    if ($cmd -match '-skipcook') { $uatSkipCook = $true }
                    if ($cmd -match '(QA_\d{6})') { $orchLabel = $Matches[1] }
                } elseif ($cmd -match 'UnrealBuildTool\.dll') {
                    $ubtPid   = [int]$p.ProcessId
                    $ubtMem   = $memGB
                    $ubtStart = $p.CreationDate
                    if ($cmd -match '-Log="([^"]+)"') { $ubtLog = $Matches[1] }
                    elseif ($cmd -match '-Log=([^\s"]+)') { $ubtLog = $Matches[1] }
                    if ($cmd -match 'FPSGAMEEditor') { $ubtTarget = 'FPSGAMEEditor' } else { $ubtTarget = 'FPSGAME' }
                }
            } elseif ($name -eq 'UnrealPak.exe') {
                $pakPid = [int]$p.ProcessId
                $pakMem = $memGB
            } elseif ($name -eq 'hdiffz.exe' -or $name -eq 'hpatchz.exe') {
                $patchPid   = [int]$p.ProcessId
                $patchMem   = $memGB
                $patchStart = $p.CreationDate
            } elseif ($name -eq 'python.exe' -and $cmd -match 'Tools[\\/]Build[\\/]QA[\\/]Audit') {
                $auxPid   = [int]$p.ProcessId
                $auxMem   = $memGB
                $auxStart = $p.CreationDate
                if ($cmd -match '([A-Za-z0-9_]+\.py)') { $auxName = $Matches[1] } else { $auxName = 'QA Audit' }
            } elseif ($name -eq 'powershell.exe' -or $name -eq 'pwsh.exe') {
                if ($cmd -match 'Watch-PackageProgress') { continue }
                if ($cmd -match '(Publish-LocalQA|Build-QA|Build-Package|Package-CodeOnly|Export-QAStage|Archive-QA|Set-QACurrent|Make-Patch)\.ps1') {
                    $scriptHit = $Matches[1]
                    $rank = switch ($scriptHit) {
                        'Export-QAStage'   { 80 }
                        'Package-CodeOnly' { 75 }
                        'Build-Package'    { 70 }
                        'Archive-QA'       { 65 }
                        'Set-QACurrent'    { 60 }
                        'Make-Patch'       { 55 }
                        'Build-QA'         { 50 }
                        'Publish-LocalQA'  { 40 }
                        default            { 30 }
                    }
                    $curRank = switch ($orchKind) {
                        'Export-QAStage'   { 80 }
                        'Package-CodeOnly' { 75 }
                        'Build-Package'    { 70 }
                        'Archive-QA'       { 65 }
                        'Set-QACurrent'    { 60 }
                        'Make-Patch'       { 55 }
                        'Build-QA'         { 50 }
                        'Publish-LocalQA'  { 40 }
                        default            { 0 }
                    }
                    if ($rank -ge $curRank) {
                        $orchKind  = $scriptHit
                        $orchPid   = [int]$p.ProcessId
                        $orchMem   = $memGB
                        $orchStart = $p.CreationDate
                        if ($cmd -match '-Number\s+(\d+)') { $orchLabel = ('QA_{0:D6}' -f [int]$Matches[1]) }
                        elseif ($cmd -match '-Profile\s+["'']?([^"''\s]+)') { $orchLabel = $Matches[1] }
                        elseif ($cmd -match '(QA_\d{6})') { $orchLabel = $Matches[1] }
                        if ($cmd -match '-ReuseFrom\s+(\d+)|-QAReuseFrom\s+(\d+)') { $script:State.IsReuseFrom = $true }
                        if ($cmd -match '-ArchiveDir\s+["'']?([^"''\s]+)') { $archFromProc = $Matches[1] }
                    }
                } elseif ($cmd -match 'Build-Editor\.ps1' -and $cmd -match 'QACodeBuild|QA_') {
                    if (-not $orchKind) {
                        $orchKind  = 'Build-Editor-QA'
                        $orchPid   = [int]$p.ProcessId
                        $orchMem   = $memGB
                        $orchStart = $p.CreationDate
                        $orchDesc  = 'QA 前置编译 FPSGAMEEditor'
                    }
                } elseif ($cmd -match 'FPSGAME_QA_History|QACodeBuild|Tools/Build/QA/Authoring\.ps1') {
                    if (-not $orchKind) {
                        $orchKind  = 'QA-Verify'
                        $orchPid   = [int]$p.ProcessId
                        $orchMem   = $memGB
                        $orchStart = $p.CreationDate
                        $orchDesc  = 'QA 历史基线/资产完整性校验中...'
                    }
                }
            }
        }
    } catch {}

    # 2. 读取 V4.2 队列状态（绝不锁 .live 文件）
    $qInfo = Get-V42QueueSnapshot
    $script:State.QueueSummary = $qInfo.Summary

    $script:State.CookerPid     = $cookerPid
    $script:State.CookerMemGB   = $cookerMem
    $script:State.UatPid        = $uatPid
    $script:State.UbtPid        = $ubtPid
    $script:State.PakPid        = $pakPid
    $script:State.AuxPid        = $auxPid
    $script:State.ScwCount      = $scw
    $script:State.CompilerCount = $compilers
    if ($archFromProc) { $script:State.ArchiveDir = $archFromProc }
    if ($orchLabel)    { $script:State.RunLabel   = $orchLabel }

    # 汇总主活跃进程信息
    if ($cookerPid -gt 0) {
        $script:State.ActiveProcName  = 'UnrealEditor-Cmd (Cook)'
        $script:State.ActiveProcPid   = $cookerPid
        $script:State.ActiveProcMemGB = $cookerMem
    } elseif ($pakPid -gt 0) {
        $script:State.ActiveProcName  = 'UnrealPak'
        $script:State.ActiveProcPid   = $pakPid
        $script:State.ActiveProcMemGB = $pakMem
    } elseif ($uatPid -gt 0) {
        $script:State.ActiveProcName  = 'UAT (BuildCookRun)'
        $script:State.ActiveProcPid   = $uatPid
        $script:State.ActiveProcMemGB = $uatMem
    } elseif ($ubtPid -gt 0) {
        $script:State.ActiveProcName  = "UBT ($ubtTarget)"
        $script:State.ActiveProcPid   = $ubtPid
        $script:State.ActiveProcMemGB = $ubtMem
    } elseif ($auxPid -gt 0) {
        $script:State.ActiveProcName  = "QA ($auxName)"
        $script:State.ActiveProcPid   = $auxPid
        $script:State.ActiveProcMemGB = $auxMem
    } elseif ($patchPid -gt 0) {
        $script:State.ActiveProcName  = 'HDiffPatch'
        $script:State.ActiveProcPid   = $patchPid
        $script:State.ActiveProcMemGB = $patchMem
    } elseif ($orchPid -gt 0) {
        $script:State.ActiveProcName  = $orchKind
        $script:State.ActiveProcPid   = $orchPid
        $script:State.ActiveProcMemGB = $orchMem
    } else {
        $script:State.ActiveProcName  = ''
        $script:State.ActiveProcPid   = 0
        $script:State.ActiveProcMemGB = 0.0
    }

    $hasActiveWork = ($cookerPid -gt 0 -or $uatPid -gt 0 -or $pakPid -gt 0 -or $ubtPid -gt 0 -or $auxPid -gt 0 -or $patchPid -gt 0 -or $orchPid -gt 0 -or $qInfo.HasPackage -or $qInfo.HasQARelated)
    $script:State.ProcessActive = $hasActiveWork

    if ($uatStart)        { $script:State.RunStartTime = $uatStart }
    elseif ($ubtStart)    { $script:State.RunStartTime = $ubtStart }
    elseif ($auxStart)    { $script:State.RunStartTime = $auxStart }
    elseif ($patchStart)  { $script:State.RunStartTime = $patchStart }
    elseif ($orchStart)   { $script:State.RunStartTime = $orchStart }
    else                  { $script:State.RunStartTime = $null }
    if ($cookStart)       { $script:State.CookStartTime = $cookStart }
    elseif (-not $hasActiveWork) { $script:State.CookStartTime = $null }

    # 3. 权威日志源路由（彻底解决旧 Log.txt 掩盖新 Saved\BuildPackage\*.log 与漏追前置/后置阶段的问题）
    $latestBpLog = Get-LatestFileInDir $script:ProjectBpDir '*.log'
    $uatMainItem = if (Test-Path -LiteralPath $script:UatMainLog) { Get-Item -LiteralPath $script:UatMainLog } else { $null }

    # 选出最新一次 UAT 打包日志（当本轮 UAT 由 Build-Package/Package-CodeOnly 启动时固定锚定该轮 Saved\BuildPackage\*.log，绝不与 AppData\Log.txt 来回跳变）
    $bestUatLog = $null
    $uatStartUtc = if ($uatStart) { $uatStart.ToUniversalTime() } else { [datetime]::MinValue }
    if ($latestBpLog -and $uatPid -gt 0 -and $latestBpLog.CreationTimeUtc -ge $uatStartUtc.AddSeconds(-30)) {
        $bestUatLog = $latestBpLog
    } elseif ($latestBpLog -and $uatMainItem) {
        if ($latestBpLog.LastWriteTimeUtc -ge $uatMainItem.LastWriteTimeUtc.AddSeconds(-60)) {
            $bestUatLog = $latestBpLog
        } else {
            $bestUatLog = $uatMainItem
        }
    } elseif ($latestBpLog) {
        $bestUatLog = $latestBpLog
    } elseif ($uatMainItem) {
        $bestUatLog = $uatMainItem
    }

    if ($uatPid -gt 0 -or $cookerPid -gt 0 -or $pakPid -gt 0) {
        # --- 路由 A：UAT 正在运行（Build / Cook / Stage / Pak / Archive） ---
        if ($bestUatLog) {
            Switch-PrimaryLog $bestUatLog.FullName 'UAT'
            $script:State.UatLogPath = $bestUatLog.FullName
            if ($bestUatLog.Name -match '(QA_\d{6})') { $script:State.RunLabel = $Matches[1] }
            if ($bestUatLog.Name -match '-Code-') { $script:State.IsCodeOnly = $true }
        }
        if ($uatSkipCook) { $script:State.IsCodeOnly = $true }
        if ($script:State.StagePrep -eq 'Pending') { $script:State.StagePrep = 'Done' }

        # 若 Cooker 活跃且存在 -abslog=Cook-*.txt，同步增量补读防止主日志缓冲延迟
        if ($cookerPid -gt 0 -and $absLogFromProc -and (Test-Path -LiteralPath $absLogFromProc)) {
            $script:State.CookLogPath = $absLogFromProc
            $cItem = Get-Item -LiteralPath $absLogFromProc
            if ($absLogFromProc -ne $script:State.CookAuxLogPath -or $cItem.CreationTimeUtc -ne $script:State.CookAuxCreatedUtc -or $cItem.Length -lt $script:State.CookAuxOffset) {
                $script:State.CookAuxLogPath    = $absLogFromProc
                $script:State.CookAuxCreatedUtc = $cItem.CreationTimeUtc
                $script:State.CookAuxOffset     = [int64]0
                $script:State.CookAuxLineBuf    = ''
            }
            $cLines = Read-AppendedLines -Path $absLogFromProc -Offset ([ref]$script:State.CookAuxOffset) -LineBuf ([ref]$script:State.CookAuxLineBuf)
            foreach ($cl in $cLines) { Parse-StreamLine $cl $true }
            if ($cItem.LastWriteTime -gt $script:State.LastLogWrite) { $script:State.LastLogWrite = $cItem.LastWriteTime }
        } else {
            $script:State.CookLogPath = $script:State.PrimaryLogPath
        }

        if ($pakPid -gt 0) {
            $script:State.StagePrep = 'Done'; $script:State.StageBuild = 'Done'; $script:State.StageCook = 'Done'
            $script:State.StageStage = 'Active'; $script:State.StagePak = 'Active'
            $script:State.RunKind = 'UAT_PAK'
            $script:State.ModeLabel = 'UnrealPak / IoStore 分块压缩中'
        } elseif ($script:State.StageArchive -eq 'Active') {
            $script:State.RunKind = 'UAT_ARCHIVE'
        } elseif ($script:State.StageStage -eq 'Active') {
            $script:State.RunKind = 'UAT_STAGE'
        } elseif ($cookerPid -gt 0 -or $script:State.StageCook -eq 'Active') {
            $script:State.RunKind = 'UAT_COOK'
        } else {
            $script:State.RunKind = 'UAT_BUILD'
            $script:State.StageBuild = 'Active'
            $script:State.ModeLabel = if ($script:State.IsCodeOnly) { '仅代码快速发包（跳过 Cook/Stage/Pak）' } else { 'UAT 编译游戏目标 (FPSGAME)' }
        }
    } elseif ($ubtPid -gt 0) {
        # --- 路由 B：UBT 独立运行（例如 QA 前置 Build-Editor.ps1 或独立编译） ---
        $logToRead = if ($ubtLog -and (Test-Path -LiteralPath $ubtLog)) { $ubtLog }
                     elseif ($qInfo.ActiveLogHint -and (Test-Path -LiteralPath $qInfo.ActiveLogHint)) { $qInfo.ActiveLogHint }
                     else { $f = Get-LatestFileInDir $script:DevBuildDir 'build-*.log'; if ($f) { $f.FullName } else { '' } }
        if ($logToRead) {
            Switch-PrimaryLog $logToRead 'UBT'
            $script:State.CookLogPath = $logToRead
            $script:State.UatLogPath  = $logToRead
        }
        $script:State.RunKind = 'EDITOR_BUILD'
        $script:State.StagePrep = 'Active'
        $script:State.StageBuild = 'Active'
        $script:State.ModeLabel = if ($ubtTarget -eq 'FPSGAMEEditor') { 'QA 前置阶段：编译 FPSGAMEEditor（V4.2）' } else { "编译目标：$ubtTarget" }
        if ($compilers -gt 0 -and $script:State.BuildTotal -eq 0) {
            $script:State.CurrentActivity = "UBT 编译/链接进行中（cl/link 活跃 $compilers 个）..."
        }
    } elseif ($auxPid -gt 0) {
        # --- 路由 C：QA 前置/后置 UE Commandlet 或 Python 校验（ready_ue / repair_ue / check_world_exports） ---
        $auxLogPath = ''
        if ($auxLog -and (Test-Path -LiteralPath $auxLog)) { $auxLogPath = $auxLog }
        elseif ($qInfo.ActiveLogHint -and (Test-Path -LiteralPath $qInfo.ActiveLogHint)) { $auxLogPath = $qInfo.ActiveLogHint }
        else { $f = Get-LatestQACodeLog; if ($f) { $auxLogPath = $f.FullName } }

        if ($auxLogPath) {
            Switch-PrimaryLog $auxLogPath 'AUX'
            $script:State.CookLogPath = $auxLogPath
            $script:State.UatLogPath  = if ($bestUatLog) { $bestUatLog.FullName } else { $auxLogPath }
        } else {
            $script:State.TailLines.Clear()
            Add-TailLine ("正在运行 $auxName (PID $auxPid，内存 ${auxMem} GB)...")
        }
        if ($auxName -match 'check_world_exports|verify_iostore') {
            $script:State.RunKind = 'QA_EXPORT'
            $script:State.StagePrep = 'Done'; $script:State.StageBuild = 'Done'; $script:State.StageCook = 'Done'
            $script:State.StageStage = 'Done'; $script:State.StagePak = 'Done'; $script:State.StageArchive = 'Active'
            $script:State.ModeLabel = "QA 后置校验：$auxName"
            $script:State.CurrentActivity = "正在校验 IoStore 地图与世界依赖 ($auxName)..."
        } else {
            $script:State.RunKind = 'QA_PREP'
            $script:State.StagePrep = 'Active'
            $script:State.ModeLabel = "QA 前置检查 / 修复：$auxName"
            $script:State.CurrentActivity = "UE 后台执行 $auxName（完成后进入正式打包）..."
        }
    } elseif ($patchPid -gt 0 -or $orchKind -eq 'Make-Patch') {
        # --- 路由 D：生成差分补丁 Make-Patch.ps1 / hdiffz ---
        $script:State.RunKind = 'QA_PATCH'
        $script:State.StagePrep = 'Done'; $script:State.StageBuild = 'Done'; $script:State.StageCook = 'Done'
        $script:State.StageStage = 'Done'; $script:State.StagePak = 'Done'; $script:State.StageArchive = 'Active'
        $script:State.ModeLabel = '正在生成并校验 QA 差分补丁（hdiffz / hpatchz）'
        $script:State.CurrentActivity = 'Make-Patch：计算二进制差分与回读验签中...'
    } elseif ($orchKind -eq 'Archive-QA' -or $orchKind -eq 'Set-QACurrent') {
        # --- 路由 E：历史归档到 Y 盘或正式切换 Current ---
        if ($bestUatLog) { Switch-PrimaryLog $bestUatLog.FullName 'UAT'; $script:State.UatLogPath = $bestUatLog.FullName; $script:State.CookLogPath = $bestUatLog.FullName }
        $script:State.RunKind = 'QA_ARCHIVE'
        $script:State.StagePrep = 'Done'; $script:State.StageBuild = 'Done'; $script:State.StageCook = 'Done'
        $script:State.StageStage = 'Done'; $script:State.StagePak = 'Done'; $script:State.StageArchive = 'Active'
        $script:State.ModeLabel = if ($orchKind -eq 'Archive-QA') { '正在将已签发版本归档至 Y 盘历史库...' } else { '正在切换 F:\FPSGAMEData\Builds\QA\Current...' }
        $script:State.CurrentActivity = $script:State.ModeLabel
    } elseif ($orchKind -in @('Export-QAStage','Build-QA','Build-Package','Package-CodeOnly','Publish-LocalQA','Build-Editor-QA','QA-Verify') -or $qInfo.HasPackage -or $qInfo.HasQARelated) {
        # --- 路由 F：编排脚本运行中（等待 V4.2 队列 / 前置地图扫描 / 后置 Export-QAStage 复用拷贝与签名） ---
        $uatFinishedForThisRun = ($bestUatLog -and $orchStart -and $bestUatLog.LastWriteTime -ge $orchStart)
        if ($uatFinishedForThisRun) {
            Switch-PrimaryLog $bestUatLog.FullName 'UAT'
            $script:State.UatLogPath  = $bestUatLog.FullName
            $script:State.CookLogPath = $bestUatLog.FullName
            if ($bestUatLog.Name -match '(QA_\d{6})') { $script:State.RunLabel = $Matches[1] }
            $script:State.RunKind = 'QA_EXPORT'
            $script:State.StageArchive = 'Active'
            $script:State.ModeLabel = "QA 封包/容器复用/SHA-256 签名中（$orchKind）"
            $script:State.CurrentActivity = "UAT 已完结，正在执行 $orchKind 复用拷贝、清单校验与数字签名..."
        } else {
            # 尚在 UAT 之前（队列排队、前置检查或准备中）：不要误显示上一轮 100% 完成！
            if ($script:State.PrimaryKind -ne 'AUX' -or $script:State.BuildResult) {
                $script:State.PrimaryLogPath = ''
                $script:State.PrimaryKind    = 'AUX'
                Reset-LogMetrics
            }
            $script:State.StagePrep = 'Active'
            $script:State.BuildResult = ''
            if ($qInfo.WaitingTickets.Count -gt 0 -and $qInfo.HasPackage) {
                $script:State.RunKind = 'QUEUE_WAIT'
                $script:State.ModeLabel = '打包任务已在 V4.2 队列排队等待窗口'
                $script:State.CurrentActivity = $qInfo.Summary
            } else {
                $script:State.RunKind = 'QA_PREP'
                $script:State.ModeLabel = if ($orchDesc) { $orchDesc } else { "QA 打包准备中（$orchKind）" }
                $script:State.CurrentActivity = "运行 $orchKind（准备阶段：基线校验 / 地图核对 / 申请 V4.2 窗口）..."
            }
            $latestAux = Get-LatestQACodeLog
            if ($latestAux -and $orchStart -and $latestAux.LastWriteTime -ge $orchStart.AddMinutes(-2)) {
                Switch-PrimaryLog $latestAux.FullName 'AUX'
                $script:State.StagePrep = 'Active'
                $script:State.CookLogPath = $latestAux.FullName
            }
        }
    } else {
        # --- 路由 G：完全空闲，展示最近一次打包结果与最终签发/门禁结论 ---
        $script:State.RunKind = 'IDLE'
        if ($bestUatLog) {
            Switch-PrimaryLog $bestUatLog.FullName 'UAT'
            $script:State.UatLogPath  = $bestUatLog.FullName
            $script:State.CookLogPath = $bestUatLog.FullName
            if ($bestUatLog.Name -match '(QA_\d{6})') { $script:State.RunLabel = $Matches[1] }
            if ($bestUatLog.Name -match '-Code-')     { $script:State.IsCodeOnly = $true }

            # 检查同批次 material-failures.txt（与 Build-Package.ps1 完全同口径）
            $matFailFile = [IO.Path]::ChangeExtension($bestUatLog.FullName, 'material-failures.txt')
            if (Test-Path -LiteralPath $matFailFile) {
                $script:State.BuildResult = 'MATERIAL_GATE'
            }

            # 检查是否已经成功签发到 F:\FPSGAMEData\Builds\QA\<Label> 或 Current（修正 -ReuseFrom 无 ARCHIVE COMMAND 日志的问题）
            if ($script:State.BuildResult -eq 'SUCCESS' -and $script:State.StageArchive -ne 'Done') {
                $lbl = $script:State.RunLabel
                $signedCandidate = if ($lbl) { Join-Path $QARoot "$lbl\Windows\version.json" } else { '' }
                $currentVerPath  = Join-Path $QARoot 'Current\Windows\version.json'
                $isSigned = ($signedCandidate -and (Test-Path -LiteralPath $signedCandidate))
                if (-not $isSigned -and $lbl -and (Test-Path -LiteralPath $currentVerPath)) {
                    $curTxt = Read-SharedText $currentVerPath
                    if ($curTxt -match [regex]::Escape($lbl)) { $isSigned = $true }
                }
                if ($isSigned) {
                    $script:State.StageArchive = 'Done'
                    $script:State.CurrentActivity = "$lbl 已通过全部门禁并完成签发"
                }
            }
        }
    }

    # 4. 实时 Archive / Export-QAStage 拷贝进度（支持原生 Archive 与 -ReuseFrom .work 目录）
    if ($script:State.StageArchive -eq 'Active') {
        $targetWorkDir = $script:State.ArchiveDir
        if (-not $targetWorkDir -or -not (Test-Path -LiteralPath $targetWorkDir)) {
            $workRoot = Join-Path $QARoot '.work'
            if (Test-Path -LiteralPath $workRoot) {
                $newestWork = Get-ChildItem -LiteralPath $workRoot -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
                if ($newestWork -and ((Get-Date) - $newestWork.LastWriteTime).TotalMinutes -lt 30) {
                    $targetWorkDir = $newestWork.FullName
                    $script:State.ArchiveDir = $targetWorkDir
                }
            }
        }
        if ($targetWorkDir) {
            $stagedDir  = Join-Path $ProjectRoot 'Saved\StagedBuilds\Windows'
            $archWinDir = Join-Path $targetWorkDir 'Windows'
            Measure-CopyProgress $stagedDir $archWinDir
            if ($script:State.CopyTotalBytes -gt 0) {
                $copyPct = [Math]::Min(100.0, 100.0 * $script:State.CopyDoneBytes / $script:State.CopyTotalBytes)
                $script:State.ModeLabel = ('归档/封包拷贝：{0:F2} / {1:F2} GB ({2:F1}%)' -f ($script:State.CopyDoneBytes / 1GB), ($script:State.CopyTotalBytes / 1GB), $copyPct)
            }
        }
    }

    # 5. 记录 Cook / 编译 / 归档拷贝 滑动窗口速度样本
    $now = Get-Date
    if ($script:State.Total -gt 0 -and $script:State.Cooked -gt 0 -and $script:State.StageCook -eq 'Active') {
        $samples = $script:State.SpeedSamples
        if ($samples.Count -eq 0 -or ($now - $samples[$samples.Count - 1].Time).TotalSeconds -ge 4) {
            $samples.Add([pscustomobject]@{ Time = $now; Cooked = $script:State.Cooked })
            while ($samples.Count -gt 2 -and ($now - $samples[0].Time).TotalSeconds -gt 180) {
                $samples.RemoveAt(0)
            }
        }
    }
    if ($script:State.BuildTotal -gt 0 -and $script:State.BuildDone -gt 0 -and ($script:State.RunKind -in @('EDITOR_BUILD','UAT_BUILD') -or $script:State.StageBuild -eq 'Active')) {
        $bs = $script:State.BuildSpeedSamples
        if ($bs.Count -eq 0 -or $bs[$bs.Count - 1].Done -ne $script:State.BuildDone) {
            $bs.Add([pscustomobject]@{ Time = $now; Done = $script:State.BuildDone })
            while ($bs.Count -gt 2 -and ($now - $bs[0].Time).TotalSeconds -gt 90) {
                $bs.RemoveAt(0)
            }
        }
    }
    if ($script:State.StageArchive -eq 'Active' -and $script:State.CopyDoneBytes -gt 0) {
        $cs = $script:State.CopySpeedSamples
        if ($cs.Count -eq 0 -or $cs[$cs.Count - 1].Bytes -ne $script:State.CopyDoneBytes) {
            $cs.Add([pscustomobject]@{ Time = $now; Bytes = $script:State.CopyDoneBytes })
            while ($cs.Count -gt 2 -and ($now - $cs[0].Time).TotalSeconds -gt 30) {
                $cs.RemoveAt(0)
            }
        }
    }

    if (-not $script:State.ProcessActive -and $script:State.MatUniqueSet.Count -gt 0 -and $script:State.BuildResult -eq 'SUCCESS') {
        $script:State.BuildResult = 'MATERIAL_GATE'
    }
}

function Format-Duration([TimeSpan]$Ts) {
    if ($Ts.TotalSeconds -lt 0) { return '--' }
    if ($Ts.TotalHours -ge 1) {
        return ('{0}h {1:D2}m {2:D2}s' -f [int][Math]::Floor($Ts.TotalHours), $Ts.Minutes, $Ts.Seconds)
    }
    return ('{0}m {1:D2}s' -f [int][Math]::Floor($Ts.TotalMinutes), $Ts.Seconds)
}

function Get-SpeedAndEta {
    $now = Get-Date
    $st  = $script:State
    $elapsedSpan = if ($st.RunStartTime) { $now - $st.RunStartTime } elseif ($st.CookStartTime) { $now - $st.CookStartTime } else { $null }
    $elapsedText = if ($elapsedSpan) { Format-Duration $elapsedSpan } else { '--' }

    # 模式 A：Editor 预编 / UAT C++ 编译阶段（显示实时“动作/分”与编译余时，不再停在 0 包/分）
    if ($st.RunKind -in @('EDITOR_BUILD','UAT_BUILD') -or ($st.StageBuild -eq 'Active' -and $st.BuildTotal -gt 0)) {
        $buildRate = 0.0
        $bs = $st.BuildSpeedSamples
        if ($bs.Count -ge 2) {
            $dt = ($bs[$bs.Count - 1].Time - $bs[0].Time).TotalSeconds
            $dd = $bs[$bs.Count - 1].Done - $bs[0].Done
            if ($dt -ge 4.0 -and $dd -gt 0) {
                $buildRate = ($dd / $dt) * 60.0
            }
        }
        if ($buildRate -le 0.0 -and $st.BuildDone -gt 0) {
            $baseStart = if ($st.RunStartTime) { $st.RunStartTime } elseif ($st.PrimaryLogCreatedUtc -ne [datetime]::MinValue) { $st.PrimaryLogCreatedUtc.ToLocalTime() } else { $null }
            if ($baseStart) {
                $bSec = ($now - $baseStart).TotalSeconds
                if ($bSec -ge 2.0) { $buildRate = ($st.BuildDone / $bSec) * 60.0 }
            }
        }
        $etaText = if ($st.BuildTotal -gt 0 -and $st.BuildDone -ge $st.BuildTotal) {
            '编译收尾 / 核验中'
        } elseif ($buildRate -gt 0.5 -and $st.BuildTotal -gt $st.BuildDone) {
            $remMin = ($st.BuildTotal - $st.BuildDone) / $buildRate
            '约 ' + (Format-Duration ([TimeSpan]::FromMinutes($remMin)))
        } elseif ($st.BuildTotal -gt 0) {
            "编译 $($st.BuildDone)/$($st.BuildTotal)"
        } else {
            '编译准备中'
        }
        return [pscustomobject]@{
            RatePerMin   = [Math]::Round($buildRate, 1)
            SpeedHeader  = '实时编译速度 / 并行工作器'
            SpeedDisplay = ('{0:F1} 动作/分' -f $buildRate)
            EtaText      = $etaText
            Elapsed      = $elapsedText
        }
    }

    # 模式 B：Archive / QA 拷贝封包阶段（显示 MB/s）
    if ($st.StageArchive -eq 'Active' -and $st.CopyTotalBytes -gt 0 -and $st.CopyDoneBytes -gt 0) {
        $mbps = 0.0
        $cs = $st.CopySpeedSamples
        if ($cs.Count -ge 2) {
            $dt = ($cs[$cs.Count - 1].Time - $cs[0].Time).TotalSeconds
            $db = $cs[$cs.Count - 1].Bytes - $cs[0].Bytes
            if ($dt -ge 2.0 -and $db -gt 0) { $mbps = ($db / 1MB) / $dt }
        }
        $etaText = if ($mbps -gt 0.5 -and $st.CopyTotalBytes -gt $st.CopyDoneBytes) {
            $remSec = (($st.CopyTotalBytes - $st.CopyDoneBytes) / 1MB) / $mbps
            '约 ' + (Format-Duration ([TimeSpan]::FromSeconds($remSec)))
        } else { '归档/签名中' }
        return [pscustomobject]@{
            RatePerMin   = [Math]::Round($mbps, 1)
            SpeedHeader  = '归档拷贝速度 / 并行工作器'
            SpeedDisplay = ('{0:F1} MB/s' -f $mbps)
            EtaText      = $etaText
            Elapsed      = $elapsedText
        }
    }

    # 模式 C：Cook 烘焙与常规阶段（包/分）
    $elapsedSec = if ($st.CookStartTime) { ($now - $st.CookStartTime).TotalSeconds } else { 0.0 }
    $ratePerMin = 0.0
    $samples = $st.SpeedSamples
    if ($samples.Count -ge 2) {
        $dt = ($samples[$samples.Count - 1].Time - $samples[0].Time).TotalSeconds
        $dc = $samples[$samples.Count - 1].Cooked - $samples[0].Cooked
        if ($dt -ge 10 -and $dc -gt 0) {
            $ratePerMin = ($dc / $dt) * 60.0
        }
    }
    if ($ratePerMin -le 0 -and $elapsedSec -ge 5 -and $st.Cooked -gt 0) {
        $ratePerMin = ($st.Cooked / $elapsedSec) * 60.0
    }
    $etaText = '--'
    if ($st.RunKind -in @('QA_PREP','QUEUE_WAIT')) {
        $etaText = '前置准备中'
    } elseif ($st.StageCook -eq 'Skipped') {
        $etaText = '跳过 Cook'
    } elseif ($st.StageCook -eq 'Done') {
        $etaText = if ($st.StageArchive -eq 'Done') { '已全部完成' } elseif ($st.StageArchive -eq 'Active') { '归档/签名中' } else { 'Cook 已完成' }
    } elseif ($ratePerMin -gt 1 -and $st.Remain -gt 0) {
        $etaMin = $st.Remain / $ratePerMin
        $etaText = '约 ' + (Format-Duration ([TimeSpan]::FromMinutes($etaMin)))
    }
    return [pscustomobject]@{
        RatePerMin   = [Math]::Round($ratePerMin, 0)
        SpeedHeader  = '实时烘焙速度 / 并行工作器'
        SpeedDisplay = ('{0:N0} 包/分' -f [Math]::Round($ratePerMin, 0))
        EtaText      = $etaText
        Elapsed      = $elapsedText
    }
}

function Compute-DisplayProgress {
    $st = $script:State
    if ($st.RunKind -eq 'EDITOR_BUILD' -or $st.RunKind -eq 'UAT_BUILD') {
        if ($st.BuildTotal -gt 0) {
            $pct = [Math]::Min(100.0, [Math]::Round(100.0 * $st.BuildDone / $st.BuildTotal, 1))
            return [pscustomobject]@{ Percent = $pct; CountText = ("编译动作 {0} / {1}（活跃编译器 {2}）" -f $st.BuildDone, $st.BuildTotal, $st.CompilerCount); Indeterminate = $false }
        }
        return [pscustomobject]@{ Percent = 0.0; CountText = ("编译准备中（活跃编译器 {0}）" -f $st.CompilerCount); Indeterminate = $true }
    }
    if ($st.RunKind -in @('QA_PREP','QUEUE_WAIT','QA_PATCH')) {
        return [pscustomobject]@{ Percent = 0.0; CountText = $st.ModeLabel; Indeterminate = $true }
    }
    if ($st.StageArchive -eq 'Active' -and $st.CopyTotalBytes -gt 0) {
        $pct = [Math]::Min(100.0, [Math]::Round(100.0 * $st.CopyDoneBytes / $st.CopyTotalBytes, 1))
        return [pscustomobject]@{ Percent = $pct; CountText = ('归档拷贝 {0:F2} / {1:F2} GB' -f ($st.CopyDoneBytes / 1GB), ($st.CopyTotalBytes / 1GB)); Indeterminate = $false }
    }
    if ($st.StageArchive -eq 'Active' -or $st.RunKind -in @('QA_EXPORT','QA_ARCHIVE')) {
        return [pscustomobject]@{ Percent = 95.0; CountText = '校验 / 复用 / 数字签名中...'; Indeterminate = $true }
    }
    if ($st.StageArchive -eq 'Done' -or ($st.BuildResult -eq 'SUCCESS' -and -not $st.ProcessActive)) {
        if ($st.Total -gt 0) {
            return [pscustomobject]@{ Percent = 100.0; CountText = ('{0:N0} / {1:N0} 包（剩余 0）' -f $st.Cooked, $st.Total); Indeterminate = $false }
        }
        return [pscustomobject]@{ Percent = 100.0; CountText = '构建与封包已完成'; Indeterminate = $false }
    }
    if ($st.Total -gt 0) {
        $pct = [Math]::Min(100.0, [Math]::Round(100.0 * $st.Cooked / $st.Total, 1))
        return [pscustomobject]@{ Percent = $pct; CountText = ('{0:N0} / {1:N0} 包（剩余 {2:N0}）' -f $st.Cooked, $st.Total, $st.Remain); Indeterminate = $false }
    }
    return [pscustomobject]@{ Percent = 0.0; CountText = '等待进度数据...'; Indeterminate = $false }
}

# --- 无头自检模式（验证全链路解析零报错） ---
if ($Snapshot) {
    Update-PackagingState
    $m = Get-SpeedAndEta
    $prog = Compute-DisplayProgress
    Write-Output 'SNAPSHOT_OK'
    Write-Output ("Active={0} | RunKind={1} | Label={2} | Proc={3}({4}) MemGB={5} | SCW={6} Compilers={7}" -f $script:State.ProcessActive, $script:State.RunKind, $script:State.RunLabel, $script:State.ActiveProcName, $script:State.ActiveProcPid, $script:State.ActiveProcMemGB, $script:State.ScwCount, $script:State.CompilerCount)
    Write-Output ("Queue: {0}" -f $script:State.QueueSummary)
    Write-Output ("Stages: Prep={0} Build={1} Cook={2} Stage={3} Pak={4} Archive={5} | Result={6}" -f $script:State.StagePrep, $script:State.StageBuild, $script:State.StageCook, $script:State.StageStage, $script:State.StagePak, $script:State.StageArchive, $script:State.BuildResult)
    Write-Output ("Progress: {0}% ({1}) | Build={2}/{3} | Cook={4}/{5} Remain={6} | Speed={7} | Elapsed={8} | ETA={9}" -f $prog.Percent, $prog.CountText, $script:State.BuildDone, $script:State.BuildTotal, $script:State.Cooked, $script:State.Total, $script:State.Remain, $m.SpeedDisplay, $m.Elapsed, $m.EtaText)
    Write-Output ("Health: Errors={0} UniqueMatFail={1} Warnings={2} | VirtAvail={3}MiB" -f $script:State.RealErrors, $script:State.MatUniqueSet.Count, $script:State.Warnings, $script:State.VirtAvailMiB)
    Write-Output ("PrimaryLog={0}" -f $script:State.PrimaryLogPath)
    exit 0
}

# --- 原生 WPF 暗色冷钢仪表盘界面 ---
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase

[xml]$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="FPSGAME 打包实时监视器 V3"
        Width="1040" Height="730" MinWidth="860" MinHeight="600"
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

        <Grid Grid.Row="0" Margin="0,0,0,10">
            <Grid.ColumnDefinitions>
                <ColumnDefinition Width="*"/>
                <ColumnDefinition Width="Auto"/>
            </Grid.ColumnDefinitions>
            <StackPanel Orientation="Vertical">
                <StackPanel Orientation="Horizontal" VerticalAlignment="Center">
                    <TextBlock Text="FPSGAME 打包实时监视器" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC"/>
                    <Border x:Name="StatusBadge" CornerRadius="11" Padding="10,3" Margin="12,0,0,0" Background="#0C4A6E" VerticalAlignment="Center">
                        <TextBlock x:Name="StatusText" Text="初始化..." FontSize="12" FontWeight="SemiBold" Foreground="#7DD3FC"/>
                    </Border>
                    <Border x:Name="VersionBadge" CornerRadius="11" Padding="9,3" Margin="8,0,0,0" Background="#1E293B" VerticalAlignment="Center" Visibility="Collapsed">
                        <TextBlock x:Name="VersionText" Text="" FontSize="12" FontWeight="SemiBold" Foreground="#FDE68A"/>
                    </Border>
                </StackPanel>
                <TextBlock x:Name="SubHeaderText" Text="纯只读监视 · 全链路追踪 QA 前置 / V4.2 队列 / 编译 / Cook / 封包 / 归档" FontSize="12" Foreground="#94A3B8" Margin="0,4,0,0"/>
                <TextBlock x:Name="QueueStatusText" Text="V4.2 队列：检测中..." FontSize="11.5" Foreground="#38BDF8" Margin="0,2,0,0" TextTrimming="CharacterEllipsis"/>
            </StackPanel>
            <StackPanel Grid.Column="1" Orientation="Horizontal" VerticalAlignment="Center">
                <CheckBox x:Name="TopMostCheck" Content="窗口置顶" Foreground="#CBD5E1" VerticalAlignment="Center" Margin="0,0,14,0" FontSize="12"/>
                <TextBlock x:Name="LastRefreshText" Text="刷新: --:--:--" FontSize="12" Foreground="#64748B" VerticalAlignment="Center"/>
            </StackPanel>
        </Grid>

        <Border Grid.Row="1" Style="{StaticResource Card}" Margin="0,0,0,10" Padding="12,10">
            <UniformGrid Columns="6">
                <Border x:Name="PillPrep" CornerRadius="6" Padding="6,6" Margin="0,0,4,0" Background="#1E293B">
                    <TextBlock x:Name="TxtPrep" Text="0. 准备/队列" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillBuild" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtBuild" Text="1. Build 编译" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillCook" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtCook" Text="2. Cook 烘焙" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillStage" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtStage" Text="3. Stage 部署" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillPak" CornerRadius="6" Padding="6,6" Margin="2,0,2,0" Background="#1E293B">
                    <TextBlock x:Name="TxtPak" Text="4. Pak/IoStore" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
                <Border x:Name="PillArchive" CornerRadius="6" Padding="6,6" Margin="4,0,0,0" Background="#1E293B">
                    <TextBlock x:Name="TxtArchive" Text="5. 归档/签名" HorizontalAlignment="Center" FontSize="12" FontWeight="SemiBold" Foreground="#94A3B8"/>
                </Border>
            </UniformGrid>
        </Border>

        <Border Grid.Row="2" Style="{StaticResource Card}" Margin="0,0,0,10">
            <StackPanel>
                <Grid Margin="0,0,0,8">
                    <Grid.ColumnDefinitions>
                        <ColumnDefinition Width="*"/>
                        <ColumnDefinition Width="Auto"/>
                    </Grid.ColumnDefinitions>
                    <StackPanel Orientation="Horizontal" VerticalAlignment="Bottom">
                        <TextBlock x:Name="BigPercentText" Text="0.0%" FontSize="30" FontWeight="Bold" Foreground="#38BDF8"/>
                        <TextBlock x:Name="PackageCountText" Text="等待进度..." FontSize="14" Foreground="#CBD5E1" VerticalAlignment="Bottom" Margin="14,0,0,5"/>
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

        <UniformGrid Grid.Row="3" Columns="4" Margin="0,0,0,10">
            <Border Style="{StaticResource Card}" Margin="0,0,8,0">
                <StackPanel>
                    <TextBlock Text="本步已用 / 预计状态" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="ElapsedText" Text="--" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC" Margin="0,4,0,2"/>
                    <TextBlock x:Name="EtaText" Text="预计剩余: --" FontSize="12" Foreground="#38BDF8"/>
                </StackPanel>
            </Border>
            <Border Style="{StaticResource Card}" Margin="0,0,8,0">
                <StackPanel>
                    <TextBlock x:Name="SpeedHeaderText" Text="实时烘焙速度 / 并行工作器" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="SpeedText" Text="0 包/分" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC" Margin="0,4,0,2"/>
                    <TextBlock x:Name="SpeedSubText" Text="SCW: 0 · 编译器: 0" FontSize="12" Foreground="#94A3B8"/>
                </StackPanel>
            </Border>
            <Border Style="{StaticResource Card}" Margin="0,0,8,0">
                <StackPanel>
                    <TextBlock Text="活跃进程内存 / 可用虚存" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="MemText" Text="空闲" FontSize="20" FontWeight="Bold" Foreground="#F8FAFC" Margin="0,4,0,2"/>
                    <TextBlock x:Name="VirtText" Text="等待诊断心跳..." FontSize="12" Foreground="#94A3B8"/>
                </StackPanel>
            </Border>
            <Border x:Name="HealthCard" Style="{StaticResource Card}">
                <StackPanel>
                    <TextBlock Text="报错与材质门禁" FontSize="11.5" Foreground="#94A3B8"/>
                    <TextBlock x:Name="ErrorSummaryText" Text="0 错 / 0 坏材质" FontSize="20" FontWeight="Bold" Foreground="#22C55E" Margin="0,4,0,2"/>
                    <TextBlock x:Name="WarningCountText" Text="Warnings: 0" FontSize="12" Foreground="#94A3B8"/>
                </StackPanel>
            </Border>
        </UniformGrid>

        <Grid Grid.Row="4" Margin="0,0,0,10">
            <Grid.RowDefinitions>
                <RowDefinition Height="120"/>
                <RowDefinition Height="8"/>
                <RowDefinition Height="*"/>
            </Grid.RowDefinitions>

            <Border Grid.Row="0" Style="{StaticResource Card}" Padding="12,8">
                <DockPanel>
                    <TextBlock x:Name="AlertHeaderText" DockPanel.Dock="Top" Text="坏材质 / 报错监控（与 Build-Package 门禁同口径）"
                               FontSize="12.5" FontWeight="SemiBold" Foreground="#CBD5E1" Margin="0,0,0,6"/>
                    <TextBox x:Name="AlertBox" IsReadOnly="True" Background="#0B1120" Foreground="#4ADE80"
                             BorderBrush="#1E293B" BorderThickness="1" FontFamily="Consolas, Microsoft YaHei UI" FontSize="11.5"
                             VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Auto" Padding="6"
                             Text="目前 0 报错、0 坏材质，状态健康。"/>
                </DockPanel>
            </Border>

            <Border Grid.Row="2" Style="{StaticResource Card}" Padding="12,8">
                <DockPanel>
                    <Grid DockPanel.Dock="Top" Margin="0,0,0,6">
                        <TextBlock Text="实时日志流（自动跟随当前阶段日志 · 最新 45 行）" FontSize="12.5" FontWeight="SemiBold" Foreground="#CBD5E1"/>
                        <CheckBox x:Name="AutoScrollCheck" Content="自动滚底" IsChecked="True" HorizontalAlignment="Right"
                                  Foreground="#94A3B8" FontSize="11.5"/>
                    </Grid>
                    <TextBox x:Name="LogBox" IsReadOnly="True" Background="#0B1120" Foreground="#CBD5E1"
                             BorderBrush="#1E293B" BorderThickness="1" FontFamily="Consolas, Microsoft YaHei UI" FontSize="11.5"
                             VerticalScrollBarVisibility="Auto" HorizontalScrollBarVisibility="Auto" Padding="6"
                             Text="正在连接最新打包/QA 任务日志..."/>
                </DockPanel>
            </Border>
        </Grid>

        <Grid Grid.Row="5">
            <Grid.ColumnDefinitions>
                <ColumnDefinition Width="*"/>
                <ColumnDefinition Width="Auto"/>
            </Grid.ColumnDefinitions>
            <StackPanel Orientation="Horizontal">
                <Button x:Name="BtnOpenLiveLog" Style="{StaticResource ActionBtn}" Content="打开当前实时日志"/>
                <Button x:Name="BtnOpenBpDir"   Style="{StaticResource ActionBtn}" Content="打开打包日志目录"/>
                <Button x:Name="BtnOpenArchive" Style="{StaticResource ActionBtn}" Content="打开 QA 输出目录"/>
                <Button x:Name="BtnRefreshNow"  Style="{StaticResource ActionBtn}" Content="立即刷新"/>
            </StackPanel>
            <TextBlock x:Name="FooterLogPath" Grid.Column="1" Text="" FontSize="11" Foreground="#64748B" VerticalAlignment="Center" MaxWidth="420" TextTrimming="CharacterEllipsis"/>
        </Grid>
    </Grid>
</Window>
'@

$reader = New-Object System.Xml.XmlNodeReader $xaml
$window = [Windows.Markup.XamlReader]::Load($reader)

$ui = @{}
foreach ($name in @(
    'StatusBadge','StatusText','VersionBadge','VersionText','SubHeaderText','QueueStatusText','TopMostCheck','LastRefreshText',
    'PillPrep','TxtPrep','PillBuild','TxtBuild','PillCook','TxtCook','PillStage','TxtStage','PillPak','TxtPak','PillArchive','TxtArchive',
    'BigPercentText','PackageCountText','ModeText','MainProgressBar','ActivityText',
    'ElapsedText','EtaText','SpeedHeaderText','SpeedText','SpeedSubText','MemText','VirtText',
    'HealthCard','ErrorSummaryText','WarningCountText',
    'AlertHeaderText','AlertBox','AutoScrollCheck','LogBox',
    'BtnOpenLiveLog','BtnOpenBpDir','BtnOpenArchive','BtnRefreshNow','FooterLogPath'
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

$refreshUi = {
    Update-PackagingState
    $m = Get-SpeedAndEta
    $prog = Compute-DisplayProgress
    $st = $script:State
    $ui['LastRefreshText'].Text = '刷新: ' + (Get-Date -Format 'HH:mm:ss')

    if ($st.RunLabel) {
        $ui['VersionBadge'].Visibility = 'Visible'
        $ui['VersionText'].Text = $st.RunLabel
    } else {
        $ui['VersionBadge'].Visibility = 'Collapsed'
    }

    if ($st.ProcessActive) {
        switch ($st.RunKind) {
            'QUEUE_WAIT'   { $ui['StatusBadge'].Background = Brush '#78350F'; $ui['StatusText'].Foreground = Brush '#FCD34D'; $ui['StatusText'].Text = 'V4.2 排队等待' }
            'QA_PREP'      { $ui['StatusBadge'].Background = Brush '#3B0764'; $ui['StatusText'].Foreground = Brush '#D8B4FE'; $ui['StatusText'].Text = 'QA 前置检查' }
            'EDITOR_BUILD' { $ui['StatusBadge'].Background = Brush '#1E3A8A'; $ui['StatusText'].Foreground = Brush '#93C5FD'; $ui['StatusText'].Text = '预编 Editor' }
            'QA_EXPORT'    { $ui['StatusBadge'].Background = Brush '#115E59'; $ui['StatusText'].Foreground = Brush '#5EEAD4'; $ui['StatusText'].Text = 'QA 封包签名中' }
            'QA_ARCHIVE'   { $ui['StatusBadge'].Background = Brush '#115E59'; $ui['StatusText'].Foreground = Brush '#5EEAD4'; $ui['StatusText'].Text = '历史归档中' }
            'QA_PATCH'     { $ui['StatusBadge'].Background = Brush '#115E59'; $ui['StatusText'].Foreground = Brush '#5EEAD4'; $ui['StatusText'].Text = '补丁生成中' }
            default        { $ui['StatusBadge'].Background = Brush '#0C4A6E'; $ui['StatusText'].Foreground = Brush '#38BDF8'; $ui['StatusText'].Text = '打包运行中' }
        }
    } elseif ($st.BuildResult -eq 'MATERIAL_GATE') {
        $ui['StatusBadge'].Background = Brush '#78350F'
        $ui['StatusText'].Foreground  = Brush '#FCD34D'
        $ui['StatusText'].Text = '材质门禁拦截'
    } elseif ($st.BuildResult -eq 'FAILED') {
        $ui['StatusBadge'].Background = Brush '#7F1D1D'
        $ui['StatusText'].Foreground  = Brush '#FCA5A5'
        $ui['StatusText'].Text = '打包失败'
    } elseif ($st.BuildResult -eq 'SUCCESS') {
        $ui['StatusBadge'].Background = Brush '#14532D'
        $ui['StatusText'].Foreground  = Brush '#86EFAC'
        $ui['StatusText'].Text = '打包完成'
    } else {
        $ui['StatusBadge'].Background = Brush '#1E293B'
        $ui['StatusText'].Foreground  = Brush '#94A3B8'
        $ui['StatusText'].Text = '空闲 / 已结束'
    }

    $lastWriteStr = if ($st.LastLogWrite) { $st.LastLogWrite.ToString('HH:mm:ss') } else { '--' }
    $pidInfo = if ($st.ActiveProcPid -gt 0) { "$($st.ActiveProcName) PID $($st.ActiveProcPid)" } else { '无活跃打包/QA 进程' }
    $ui['SubHeaderText'].Text = "$pidInfo · 日志最后写入 $lastWriteStr · 纯只读不锁文件"
    $ui['QueueStatusText'].Text = $st.QueueSummary

    Set-StagePill $ui['PillPrep']    $ui['TxtPrep']    '0. 准备/队列'   $st.StagePrep
    Set-StagePill $ui['PillBuild']   $ui['TxtBuild']   '1. Build 编译'  $st.StageBuild
    Set-StagePill $ui['PillCook']    $ui['TxtCook']    '2. Cook 烘焙'   $st.StageCook
    Set-StagePill $ui['PillStage']   $ui['TxtStage']   '3. Stage 部署'  $st.StageStage
    Set-StagePill $ui['PillPak']     $ui['TxtPak']     '4. Pak/IoStore' $st.StagePak
    Set-StagePill $ui['PillArchive'] $ui['TxtArchive'] '5. 归档/签名'   $st.StageArchive

    $ui['MainProgressBar'].IsIndeterminate = [bool]$prog.Indeterminate
    if (-not $prog.Indeterminate) {
        $ui['MainProgressBar'].Value = $prog.Percent
        $ui['BigPercentText'].Text = ('{0:F1}%' -f $prog.Percent)
    } else {
        $ui['BigPercentText'].Text = '进行中'
    }
    $ui['PackageCountText'].Text = $prog.CountText
    $ui['ModeText'].Text = $st.ModeLabel
    $ui['ActivityText'].Text = '当前活动：' + $st.CurrentActivity

    $ui['ElapsedText'].Text = $m.Elapsed
    $ui['EtaText'].Text = '状态/余时: ' + $m.EtaText
    $ui['SpeedHeaderText'].Text = $m.SpeedHeader
    $ui['SpeedText'].Text = $m.SpeedDisplay
    $ui['SpeedSubText'].Text = ('SCW: {0} · cl/link: {1}' -f $st.ScwCount, $st.CompilerCount)
    $ui['MemText'].Text = if ($st.ActiveProcPid -gt 0) { ('{0:F2} GB' -f $st.ActiveProcMemGB) } else { '空闲' }
    $virtStr = if ($st.VirtAvailMiB -gt 0) { ('可用虚存: {0:F1} GiB · 句柄 {1:N0}' -f ($st.VirtAvailMiB / 1024.0), $st.OpenHandles) } elseif ($st.ActiveProcPid -gt 0) { $st.ActiveProcName } else { '等待诊断心跳...' }
    $ui['VirtText'].Text = $virtStr

    $matCnt = $st.MatUniqueSet.Count
    $errCnt = $st.RealErrors
    $ui['ErrorSummaryText'].Text = ("{0} 错 / {1} 坏材质" -f $errCnt, $matCnt)
    $ui['WarningCountText'].Text = ("Warnings: {0:N0}" -f $st.Warnings)
    if ($errCnt -gt 0) {
        $ui['ErrorSummaryText'].Foreground = Brush '#F87171'
        $ui['HealthCard'].BorderBrush = Brush '#EF4444'
    } elseif ($matCnt -gt 0) {
        $ui['ErrorSummaryText'].Foreground = Brush '#FBBF24'
        $ui['HealthCard'].BorderBrush = Brush '#F59E0B'
    } else {
        $ui['ErrorSummaryText'].Foreground = Brush '#4ADE80'
        $ui['HealthCard'].BorderBrush = Brush '#1E293B'
    }

    if ($matCnt -eq 0 -and $errCnt -eq 0) {
        $ui['AlertBox'].Foreground = Brush '#4ADE80'
        $ui['AlertBox'].Text = '目前 0 致命错、0 坏材质编译失败，全部门禁正常。'
    } else {
        $alertLines = New-Object System.Collections.Generic.List[string]
        if ($matCnt -gt 0) {
            $alertLines.Add("=== 材质编译失败（共 $matCnt 个坏材质 / $($st.MatFailures.Count) 条 SM5·SM6 记录，会触发 Build-Package 门禁）===")
            foreach ($v in $st.MatFailures.Values) { $alertLines.Add("  • $v") }
        }
        if ($errCnt -gt 0) {
            $alertLines.Add("=== 致命/错误日志（共 $errCnt 条，展示最近记录）===")
            foreach ($e in $st.ErrorLines) { $alertLines.Add("  ! $e") }
        }
        $ui['AlertBox'].Foreground = if ($errCnt -gt 0) { Brush '#FCA5A5' } else { Brush '#FDE68A' }
        $ui['AlertBox'].Text = ($alertLines -join "`r`n")
    }

    if ($st.TailLines.Count -gt 0) {
        $ui['LogBox'].Text = ($st.TailLines -join "`r`n")
        if ($ui['AutoScrollCheck'].IsChecked) {
            $ui['LogBox'].ScrollToEnd()
        }
    }
    $ui['FooterLogPath'].Text = if ($st.PrimaryLogPath) { $st.PrimaryLogPath } else { '' }
}

$ui['TopMostCheck'].Add_Checked({ $window.Topmost = $true })
$ui['TopMostCheck'].Add_Unchecked({ $window.Topmost = $false })
$ui['BtnRefreshNow'].Add_Click({ & $refreshUi })
$ui['BtnOpenLiveLog'].Add_Click({
    $p = if ($script:State.PrimaryLogPath -and (Test-Path -LiteralPath $script:State.PrimaryLogPath)) { $script:State.PrimaryLogPath } else { $script:State.CookLogPath }
    if ($p -and (Test-Path -LiteralPath $p)) { Start-Process notepad.exe -ArgumentList "`"$p`"" }
})
$ui['BtnOpenBpDir'].Add_Click({
    if (Test-Path -LiteralPath $script:ProjectBpDir) { Start-Process explorer.exe -ArgumentList "`"$($script:ProjectBpDir)`"" }
})
$ui['BtnOpenArchive'].Add_Click({
    $target = if ($script:State.ArchiveDir -and (Test-Path -LiteralPath $script:State.ArchiveDir)) { $script:State.ArchiveDir }
              elseif (Test-Path -LiteralPath $QARoot) { $QARoot } else { $script:ProjectBpDir }
    if (Test-Path -LiteralPath $target) { Start-Process explorer.exe -ArgumentList "`"$target`"" }
})

$timer = New-Object System.Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromMilliseconds([Math]::Max(500, $RefreshMs))
$timer.Add_Tick($refreshUi)
$window.Add_Loaded({ & $refreshUi; $timer.Start() })
$window.Add_Closed({ $timer.Stop() })

[void]$window.ShowDialog()
