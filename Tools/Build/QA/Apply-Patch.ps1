# Runs from the trusted initial build. Patch directories are data, never scripts.
[CmdletBinding()]
param()
. "$PSScriptRoot/Common.ps1"
$game = [IO.Directory]::GetParent($PSScriptRoot).FullName
$versionFile = Get-QAPath $game 'version.json'
$active = Get-QAPath $game 'QAUpdater/Active'
$pub = Get-QAPublicKey (Get-QAPath $game 'QAUpdater/Publisher.xml')
$hpatch = Get-QAPath $game 'QAUpdater/hpatchz.exe'

function Set-QAGate([byte]$Byte) {
    $lease.Position = 0
    $lease.WriteByte($Byte)
    $lease.Flush($true)
}

function Get-QAOffers($Installed) {
    $baseHash = Get-QAHash $versionFile
    foreach ($folder in [IO.Directory]::EnumerateDirectories($game,($Installed.Label + '_to_QA_*'))) {
        $name = [IO.Path]::GetFileName($folder)
        if ($name -cnotmatch '^QA_\d{6}_to_QA_\d{6}$') { continue }
        Assert-QANoLink $folder
        $doc = Read-QASigned (Get-QAPath $folder 'patch.json') $pub 'Patch'
        if ($doc.Label -cne $name -or $doc.From -ne $Installed.Number -or $doc.Source -ne $baseHash) {
            throw "补丁与当前安装的版本不符，未修改游戏。 $name"
        }
        $targetFile = Get-QAPath $folder 'version.json'
        Assert-QAHash $targetFile $doc.Target
        $next = Read-QAVersion $targetFile $pub
        if ($next.Number -ne $doc.To -or $name -cne ($Installed.Label + '_to_' + $next.Label)) {
            throw '补丁目标与版本清单不一致。'
        }
        [pscustomobject]@{Folder=$folder; Doc=$doc; Next=$next; Number=[int]$next.Number
            IntentHash=(Get-QAHash (Get-QAPath $folder 'patch.json'))}
    }
}

function Find-QAPreparation($Offer, $Plan) {
    # Recover only our own completed outputs, never adopt an arbitrary scratch directory.
    $allowed = @{'intent.json'=$Offer.IntentHash; 'before.json'=$Offer.Doc.Source; 'after.json'=$Offer.Doc.Target}
    foreach ($op in $Plan) { if ($op.After) { $allowed["$($op.Index).new"]=$op.After.Hash } }
    foreach ($folder in [IO.Directory]::EnumerateDirectories($PSScriptRoot,'Prepare-*')) {
        if ([IO.Path]::GetFileName($folder) -cnotmatch '^Prepare-[a-f0-9]{32}$') { continue }
        try {
            Assert-QANoLink $folder
            foreach ($file in [IO.Directory]::EnumerateFileSystemEntries($folder)) {
                $name = [IO.Path]::GetFileName($file)
                if (!$allowed.ContainsKey($name)) { throw 'Unmanaged file' }
                Assert-QAHash (Get-QAPath $folder $name) $allowed[$name]
            }
            foreach ($name in @('intent.json','before.json','after.json')) {
                if (![IO.File]::Exists((Get-QAPath $folder $name))) { throw 'Incomplete metadata' }
            }
            return $folder
        } catch { Write-Warning "跳过不完整或来源不明的临时目录 $folder" }
    }
}

function New-QACandidate($Offer, $Plan, [string]$Stage, [switch]$Resume) {
    $blobs = @{}
    foreach ($b in $Offer.Doc.Blobs) {
        $id = [string]$b.Index
        if ($blobs.ContainsKey($id) -or $b.Mode -notin @('full','delta')) { throw '补丁条目无效。' }
        $blobs[$id] = $b
    }
    [long]$space = 128MB
    foreach ($op in $Plan) {
        $live = Get-QAPath $game $op.Path
        if (!$op.Before -and (Test-Path -LiteralPath $live)) { throw "发现同名本地文件，未覆盖。 $live" }
        if ($op.After -and ![IO.File]::Exists((Get-QAPath $Stage "$($op.Index).new"))) {
            $space += $op.After.Size
        }
    }
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($game))
    if ($drive.AvailableFreeSpace -lt $space) {
        throw ("磁盘空间不足，需要额外 {0:N2} GiB 用来重建变化的文件。" -f ($space/1GB))
    }
    if (!$Resume) {
        [void][IO.Directory]::CreateDirectory($Stage)
        [IO.File]::Copy((Get-QAPath $Offer.Folder 'patch.json'),"$Stage/intent.json")
        [IO.File]::Copy($versionFile,"$Stage/before.json")
        [IO.File]::Copy((Get-QAPath $Offer.Folder 'version.json'),"$Stage/after.json")
    }
    Assert-QAHash "$Stage/intent.json" $Offer.IntentHash
    $intent = Read-QASigned "$Stage/intent.json" $pub 'Patch'
    if ($intent.Source -ne $Offer.Doc.Source -or $intent.Target -ne $Offer.Doc.Target) {
        throw '准备更新时补丁清单发生了变化。'
    }
    Assert-QAHash "$Stage/before.json" $Offer.Doc.Source
    Assert-QAHash "$Stage/after.json" $Offer.Doc.Target
    foreach ($op in $Plan) {
        if (!$op.After) { continue }
        $id = [string]$op.Index
        if (!$blobs.ContainsKey($id)) { throw "缺少补丁数据 $id" }
        $b = $blobs[$id]
        $blobs.Remove($id)
        $payload = Get-QAPath $Offer.Folder "$id.bin"
        $out = Get-QAPath $Stage "$id.new"
        if ($Resume -and [IO.File]::Exists($out)) {
            Assert-QAHash $out $op.After.Hash
            continue
        }
        $live = Get-QAPath $game $op.Path
        Write-Host ("重建 {0} / {1}  {2}" -f ($op.Index+1),$Plan.Count,$op.Path)
        # Keep a read lease on the exact verified blob through the native invocation.
        $pin = [IO.File]::OpenRead($payload)
        try {
            if ($pin.Length -ne $b.Size) { throw "补丁数据长度不符 $id" }
            Assert-QAHash $payload $b.Hash
            if ($b.Mode -eq 'delta') {
                if (!$op.Before) { throw '新增文件不能使用旧版差分。' }
                & $hpatch $live $payload $out
                if ($LASTEXITCODE -ne 0) { throw "重建失败 $($op.Path)" }
            } else {
                [IO.File]::Copy($payload,$out)
            }
        } finally { $pin.Dispose() }
        Assert-QAHash $out $op.After.Hash
    }
    if ($blobs.Count) { throw '补丁含有多余条目。' }
}

function Install-QACandidate($Plan, $Next) {
    foreach ($op in $Plan) {
        $id = $op.Index
        $live = Get-QAPath $game $op.Path
        if ($op.Before) {
            $old = Get-QAPath $active "$id.old"
            [IO.File]::Move($live,$old)
            Assert-QAHash $old $op.Before.Hash
        }
        if ($op.After) {
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($live))
            [IO.File]::Move((Get-QAPath $active "$id.new"),$live)
        }
    }
    # Check the live installation while rollback is still possible, before committing.
    Assert-QAInstalled $game $Next
    # Commit point. The two signed inventories in Active remain intact across a power loss.
    $previous = Get-QAPath $active 'previous.json'
    if (Test-Path -LiteralPath $previous) { throw '事务目录已有其他备份，停止提交。' }
    $install = Get-QAPath $active 'install.json'
    [IO.File]::Copy((Get-QAPath $active 'after.json'),$install)
    [IO.File]::Replace($install,$versionFile,$previous)
}

function Undo-QACandidate($Plan) {
    foreach ($op in $Plan) {
        $live = Get-QAPath $game $op.Path
        $old = Get-QAPath $active "$($op.Index).old"
        $new = Get-QAPath $active "$($op.Index).new"
        if ($op.Before -and ![IO.File]::Exists($old)) {
            Assert-QAHash $live $op.Before.Hash
            continue
        }
        if ($op.Before) { Assert-QAHash $old $op.Before.Hash }
        if ([IO.File]::Exists($live)) {
            if (!$op.After -or [IO.File]::Exists($new)) { throw "恢复时发现外部文件，已保留。 $live" }
            Assert-QAHash $live $op.After.Hash
            [IO.File]::Move($live,$new)
        }
        if ($op.Before) { [IO.File]::Move($old,$live) }
    }
}

function Remove-QAScratch([string]$Folder, $Plan, $Intent, [string]$IntentHash, [switch]$Committed) {
    # Ignore unknown files even if their names look like valid transaction slots.
    $owned = @{
        'before.json'=$Intent.Source; 'after.json'=$Intent.Target; 'intent.json'=$IntentHash
    }
    if ($Committed) { $owned['previous.json']=$Intent.Source }
    else { $owned['install.json']=$Intent.Target }
    foreach ($op in $Plan) {
        if ($Committed -and $op.Before) { $owned["$($op.Index).old"]=$op.Before.Hash }
        if (!$Committed -and $op.After) { $owned["$($op.Index).new"]=$op.After.Hash }
    }
    foreach ($name in $owned.Keys) {
        $p = Get-QAPath $Folder $name
        if ([IO.File]::Exists($p) -and (Get-QAHash $p) -eq $owned[$name]) {
            [IO.File]::Delete($p)
        }
    }
    [IO.Directory]::Delete($Folder,$false)
}

function Complete-QATransaction([switch]$JustVerified, [switch]$AlreadyReady) {
    $beforeFile = Get-QAPath $active 'before.json'
    $afterFile = Get-QAPath $active 'after.json'
    $intentFile = Get-QAPath $active 'intent.json'
    $intent = Read-QASigned $intentFile $pub 'Patch'
    $intentHash = Get-QAHash $intentFile
    Assert-QAHash $beforeFile $intent.Source
    Assert-QAHash $afterFile $intent.Target
    $before = Read-QAVersion $beforeFile $pub
    $after = Read-QAVersion $afterFile $pub
    if ($intent.From -ne $before.Number -or $intent.To -ne $after.Number) { throw '事务版本不匹配。' }
    $plan = @(Get-QAChanges $before $after)
    $boot = Get-QABootstrapHash $game
    if ($before.BootstrapHash -ne $boot) { throw '本地更新器与事务版本不符。' }
    if (![IO.File]::Exists($versionFile)) {
        if ($AlreadyReady) { throw '找不到当前版本，已保留原目录。' }
        # A failed ReplaceFile may have moved the old file aside.
        [IO.File]::Copy($beforeFile,$versionFile)
    }
    $current = Get-QAHash $versionFile
    if ($current -eq (Get-QAHash $afterFile)) {
        $result = $after
    } elseif ($current -eq (Get-QAHash $beforeFile)) {
        # Gate still open means the first move never started, or recovery already finished.
        if (!$AlreadyReady) { Undo-QACandidate $plan }
        $result = $before
    } else { throw '发现其他版本写入。请保留 QAUpdater\Active 并联系开发者。' }
    if (!$JustVerified -or $result.Id -eq $before.Id) { Assert-QAInstalled $game $result }
    Set-QAGate 49
    $retired = Get-QAPath $PSScriptRoot ('Done-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::Move($active,$retired)
    try { Remove-QAScratch $retired $plan $intent $intentHash -Committed:($result.Id -eq $after.Id) }
    catch { Write-Warning "游戏已恢复可用，临时文件保留在 $retired" }
    Write-Host "当前可用版本 $($result.Label)"
}

function Invoke-QAUpdate {
    if ($lease.Length -ne 1) { throw '游戏更新锁异常。' }
    $state = $lease.ReadByte()
    if ($state -notin @(48,49)) { throw '更新状态异常。请保留原目录并联系开发者。' }
    if ([IO.Directory]::Exists($active)) {
        Write-Host '发现未结束的更新，正在恢复。'
        Complete-QATransaction -AlreadyReady:($state -eq 49)
    } elseif ($state -ne 49) { throw '缺少上一次更新记录，请保留原目录并联系开发者。' }
    $installed = Read-QAVersion $versionFile $pub
    Assert-QAIdentity $game $installed
    Write-Host ("已安装 {0}  发行标识 {1}  联机协议 {2}" -f $installed.Label,$installed.Id.Substring(0,8),$installed.Protocol)
    if ((Get-QABootstrapHash $game) -ne $installed.BootstrapHash) { throw '更新器已被修改，停止更新。' }
    Assert-QAHash $hpatch $qaPatchHash
    $offers = @(Get-QAOffers $installed | Sort-Object Number -Descending)
    if (!$offers.Count) {
        Write-Host "没有匹配的补丁。请把以 $($installed.Label)_to_QA_ 开头的补丁文件夹解压到 FPSGAME.exe 旁。"
        return
    }
    $offer = $offers[0]
    $plan = @(Get-QAChanges $installed $offer.Next)
    Write-Host "正在校验 $($installed.Label) 并准备升级到 $($offer.Next.Label)。请勿启动游戏。"
    Assert-QAInstalled $game $installed
    $stage = Find-QAPreparation $offer $plan
    $resume = [bool]$stage
    if (!$resume) { $stage = Get-QAPath $PSScriptRoot ('Prepare-' + [guid]::NewGuid().ToString('N')) }
    else { Write-Host '继续上一次已校验的更新。' }
    try {
        New-QACandidate $offer $plan $stage -Resume:$resume
        [IO.Directory]::Move($stage,$active)
    } catch {
        if ([IO.Directory]::Exists($stage)) {
            try { Remove-QAScratch $stage $plan $offer.Doc $offer.IntentHash } catch { Write-Warning "请保留 $stage" }
        }
        throw
    }
    Set-QAGate 48
    try { Install-QACandidate $plan $offer.Next }
    catch {
        $reason = $_.Exception.Message
        Complete-QATransaction
        throw "更新中止。$reason"
    }
    Complete-QATransaction -JustVerified
    Write-Host '更新完成。请与房主确认版本一致后启动游戏。'
}

$lease = $null
try {
    foreach ($proc in @(Get-Process -Name 'FPSGAME','FPSGAME-Win64-Development' -ErrorAction SilentlyContinue)) {
        if (!$proc.Path -or $proc.Path.StartsWith(($game.TrimEnd('\') + '\'),[StringComparison]::OrdinalIgnoreCase)) {
            throw '请先退出这个目录的游戏，等待房主和客机完成保存。'
        }
    }
    try {
        $lease = [IO.File]::Open((Get-QAPath $game $qaGate),[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    } catch { throw '无法独占游戏目录。请关闭游戏及其他更新窗口，并确认目录可写。' }
    Invoke-QAUpdate
} catch {
    Write-Host ("更新未完成，请关闭游戏后重试。{0}" -f $_.Exception.Message) -ForegroundColor Red
    exit 1
} finally {
    if ($lease) { $lease.Dispose() }
    $pub.Dispose()
}
exit 0
