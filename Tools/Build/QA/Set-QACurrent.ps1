# One developer installation. Nothing is deleted. Retire numbered builds only
# after independent recovery checks, using the project's manual retirement rules.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$Number,
    [ValidateRange(0,999999)][int]$SeedFrom=0,
    [switch]$Promote,
    [switch]$PreserveOpenFolders,
    [ValidateRange(0,1440)][int]$WaitForPlayMinutes=0,
    [string]$ArchiveRoot=('Y:\'+[char]0x5907+[char]0x4efd+'\FPSGAME_QA_History'),
    [string]$Root='F:\FPSGAMEData\Builds\QA'
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
. "$PSScriptRoot/Symbols.ps1"
if ($PreserveOpenFolders) {
    if (!$Promote) {throw 'Preserving open folders requires an independent promotion.'}
    . "$PSScriptRoot/Rotate-OpenFolders.ps1"
}
$label=Get-QALabel $Number
$Root=(Get-Item -LiteralPath $Root).FullName
$source=Get-QAPath $Root $label
$dest=Get-QAPath $Root 'Current'
$existing=[IO.Directory]::Exists($dest)
if ($SeedFrom -and ($existing -or $SeedFrom -ge $Number)) { throw 'Seed only the first installation from an earlier release.' }
$key=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml')
$lock=$null
$leases=[Collections.Generic.List[IDisposable]]::new()
$boot=@('QAUpdater/Apply-Patch.ps1','QAUpdater/Common.ps1','QAUpdater/hpatchz.exe',
        'QAUpdater/Publisher.xml','QAUpdater/HDiffPatch-LICENSE.txt','Update.cmd','QA-Readme.txt')
function Open-QALocalRelease([string]$Folder,[int]$WaitMinutes=0) {
    $game=Get-QAPath $Folder 'Windows'
    $gate=Get-QAPath $game $qaGate
    $timer=[Diagnostics.Stopwatch]::StartNew()
    $nextMessage=0
    while ($true) {
        try {
            # Hold the actual exclusive session lease from here through the
            # switch. A process check alone has a race with a new launch.
            $handle=[IO.File]::Open($gate,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Delete)
            break
        } catch {
            $winError=$_.Exception.GetBaseException().HResult -band 65535
            if (!$WaitMinutes -or $winError -notin 32,33) {throw}
            if ($timer.Elapsed.TotalMinutes -ge $WaitMinutes) {
                throw "QA session still active. Signed candidate retained. Resume Set-QACurrent -Number $Number -Promote after exit."
            }
            if ($timer.Elapsed.TotalSeconds -ge $nextMessage) {
                Write-Host "[QA] WaitingForPlayerExit: $game. Save and exit to switch to $label. No build ticket held."
                $nextMessage=$timer.Elapsed.TotalSeconds+60
            }
            Start-Sleep -Seconds 3
        }
    }
    $leases.Add($handle)
    if ($handle.Length -ne 1 -or $handle.ReadByte() -ne 49 -or [IO.Directory]::Exists((Get-QAPath $game 'QAUpdater/Active'))) {
        throw "Game or updater not ready: $game"
    }
    $ver=Read-QAVersion (Get-QAPath $game 'version.json') $key
    Assert-QAIdentity $game $ver
    if ((Get-QABootstrapHash $game) -ne $ver.BootstrapHash) { throw "Unexpected updater in $game" }
    return $ver
}
function Copy-QALocalFile([string]$From,[string]$To,[string]$Hash) {
    Assert-QANoLink $From
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($To))
    [IO.File]::Copy($From,$To,$false)
    Assert-QAHash $To $Hash
}
function Save-QALocalTree([string]$Base,[string]$Rel,[string]$Target,[hashtable]$Rows) {
    $dir=Get-QAPath $Base $Rel
    if (![IO.Directory]::Exists($dir)) { return }
    foreach ($entry in [IO.Directory]::EnumerateFileSystemEntries($dir)) {
        Assert-QANoLink $entry
        $name="$Rel/$([IO.Path]::GetFileName($entry))"
        if ([IO.Directory]::Exists($entry)) {
            if ($name -notmatch '^Windows/(Engine|FPSGAME)/Saved/(Logs|Crashes|Config/CrashReportClient)$') {
                Save-QALocalTree $Base $name $Target $Rows
            }
        } else {
            $Rows[$name]=Get-QAHash $entry
            if ($Target) { Copy-QALocalFile $entry (Get-QAPath $Target $name) $Rows[$name] }
        }
    }
}
try {
    $lock=[IO.File]::Open((Get-QAPath $Root '.current.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    if ([IO.Directory]::Exists($dest) -ne $existing) { throw 'Another QA switch completed. Re-evaluate the current release.' }
    $history=Get-QAPath $Root 'Diagnostics/Current'
    if (!$existing -and [IO.Directory]::Exists($history)) {
        # A process may have been interrupted between the two directory renames.
        # A clean install here would leave that player's saves in the previous tree.
        foreach ($file in [IO.Directory]::EnumerateFiles($history,'Current-*.json')) {
            $state=Get-Content -LiteralPath $file -Raw|ConvertFrom-Json
            if ($state.Previous -and [IO.Directory]::Exists($state.Previous)) {
                throw "Previous installation still present at $($state.Previous). Recover it before switching."
            }
        }
    }
    $old=$null
    $prior=$null
    if ($existing) {
        $old=$dest
        if ($Promote) {
            # Verify the candidate while the current player is still active.
            # No personal files are read until the old gate has been acquired.
            $oldManifest=Get-QAHash (Get-QAPath $old 'Windows/version.json')
            $prior=Get-QACurrentVersion $Root
        } else {
            $prior=Open-QALocalRelease $old
        }
        if ($prior.Number -eq $Number) {
            Assert-QAInstalled "$old/Windows" $prior
            Write-Output "Already active: $dest\Windows\FPSGAME.exe"
            return
        }
    } elseif ($SeedFrom) {
        $old=Get-QAPath $Root (Get-QALabel $SeedFrom)
        $prior=Open-QALocalRelease $old
        if ($prior.Number -ne $SeedFrom) { throw 'Wrong save source.' }
    }
    $ver=Open-QALocalRelease $source
    if ($ver.Label -cne $label -or ($prior -and ($prior.Number -ge $Number -or $prior.SaveFamily -ne $ver.SaveFamily))) {
        throw 'Wrong number, downgrade, or incompatible save family.'
    }
    foreach ($sub in 'Windows/FPSGAME/Saved','Windows/Engine/Saved') {
        if (Test-Path -LiteralPath (Get-QAPath $source $sub)) { throw "Unexpected player state in new release: $sub" }
    }
    $mapReceipt=Get-QAPath $source 'Evidence/map-coverage.json'
    $signed=Read-QASigned (Get-QAPath $source 'Evidence/input-receipt.json') $key 'CodeInputs'
    Assert-QAHash $mapReceipt $signed.MapCoverage
    Assert-QAHash "$source/Windows/version.json" $signed.Version
    $maps=Get-Content -LiteralPath $mapReceipt -Raw | ConvertFrom-Json
    if (!$maps.stageChecked -or $maps.issues.Count -or !$maps.maps.Count -or $signed.Label -cne $label) { throw 'Missing map coverage.' }
    # A freshly staged independent local candidate can be renamed directly.
    # A release sharing hard links with another version still requires a copy.
    $bytes=[long]($ver.Files|Measure-Object Size -Sum).Sum
    if ($Promote) {
        if (!$existing -or $SeedFrom) { throw 'Direct rotation requires an installed baseline.' }
        $stage=Get-Content -LiteralPath (Get-QAPath $source 'Evidence/stage-reuse.json') -Raw|ConvertFrom-Json
        if (!$stage.independent -or $stage.sharedContainers -or $stage.baseId -cne $prior.Id) {
            throw 'The independent stage must be built against the active release.'
        }
        foreach ($release in @($prior,$ver)) {
            $index=Read-QASigned (Get-QAPath $ArchiveRoot "$($release.Label)/archive.json") $key 'Archive'
            $tree=if ($release.Number -eq $Number) { $source } else { $old }
            if ($index.Label -cne $release.Label) { throw 'Unexpected history label.' }
            if ($release.Number -eq $prior.Number) {$priorIndex=$index}
            Assert-QAHash "$tree/Windows/version.json" $index.Manifest
        }
        $null=Read-QAInputReceipt $key $Root $label
        Assert-QAHash "$source/Evidence/world-containers.json" $signed.ContainerCoverage
        Assert-QAHash "$source/Evidence/world-catalogs.json" $signed.DungeonCatalogs
        $items=@(Get-ChildItem -LiteralPath $source -Recurse -Force)
        if (@($items | Where-Object { $_.LinkType -or ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) }).Count) {
            throw 'An independent local candidate cannot contain linked files.'
        }
        $expected=@{}
        foreach ($row in $index.Members) { if ($row.Path -notlike 'Patches/*') { $expected[$row.Path]=$row } }
        foreach ($item in $items) {
            if ($item.PSIsContainer) { continue }
            $name=$item.FullName.Substring($source.Length+1).Replace('\','/')
            if (!$expected.ContainsKey($name)) { throw "Unknown candidate file: $name" }
            if ($name -eq "Windows/$qaGate") {
                # The exact one-byte value was checked under an exclusive read
                # lease. A second File.OpenRead would conflict with that lease.
                $sha=[Security.Cryptography.SHA256]::Create()
                try { $readyHash=[BitConverter]::ToString($sha.ComputeHash([byte[]]@(49))).Replace('-','') }
                finally { $sha.Dispose() }
                if ($expected[$name].Hash -ne $readyHash) { throw 'Archived gate is not ready.' }
            } else { Assert-QAHash $item.FullName $expected[$name].Hash }
            $expected.Remove($name)
        }
        if ($expected.Count) { throw 'An archived member is missing from the local candidate.' }
        $lockedPrior=Open-QALocalRelease $old $WaitForPlayMinutes
        Assert-QAHash (Get-QAPath $old 'Windows/version.json') $oldManifest
        if ($lockedPrior.Id -cne $prior.Id) {throw 'Current changed during candidate verification.'}
        $prior=$lockedPrior
        $bytes=0L
    }
    [long]$userBytes=0
    if ($old) {
        foreach ($sub in 'Windows/FPSGAME/Saved','Windows/Engine/Saved') {
            $oldState=Get-QAPath $old $sub
            if ([IO.Directory]::Exists($oldState)) {
                $measure=Get-ChildItem -LiteralPath $oldState -Force -File -Recurse | Measure-Object -Property Length -Sum
                if ($measure.Count) { $userBytes += $measure.Sum }
            }
        }
    }
    if ($Promote) { Assert-QARotationRoom $Root ($userBytes+512MB) $prior }
    else { Assert-QARoom $Root ($bytes+$userBytes+512MB) 64GB }
    $work=New-QAWorkDir $Root ('Current-'+$label)
    $id=[IO.Path]::GetFileName($work)
    $journal=Get-QAPath $Root "Diagnostics/Current/$id.json"
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($journal))
    $receipt=[ordered]@{State='Preparing';Number=$Number;Id=$ver.Id;From=$old;Source=$source;Candidate=$work;Destination=$dest;Previous='';Manifest=$signed.Version;Personal=@{}}
    function Record-QASwitch([string]$State) {
        $receipt.State=$State
        $receipt|ConvertTo-Json -Depth 5|Set-Content -LiteralPath $journal -Encoding UTF8
    }
    Record-QASwitch 'Preparing'
    if (!$Promote) {
    foreach ($entry in $ver.Files) {
        $rel="Windows/$($entry.Path)"
        Copy-QALocalFile (Get-QAPath $source $rel) (Get-QAPath $work $rel) $entry.Hash
    }
    foreach ($name in ($boot+@('version.json'))) {
        $rel="Windows/$name"
        $from=Get-QAPath $source $rel
        Copy-QALocalFile $from (Get-QAPath $work $rel) (Get-QAHash $from)
    }
    [IO.File]::WriteAllText((Get-QAPath $work "Windows/$qaGate"),'1',$qaUtf8)
    foreach ($e in Get-ChildItem -LiteralPath (Get-QAPath $source 'Evidence') -Force) {
        if ($e.PSIsContainer -or $e.LinkType) { throw 'Unexpected release evidence structure.' }
        Copy-QALocalFile $e.FullName (Get-QAPath $work "Evidence/$($e.Name)") (Get-QAHash $e.FullName)
    }
    if ([IO.File]::Exists("$source/prebuild.json")) {
        Copy-QALocalFile (Get-QAPath $source 'prebuild.json') "$work/prebuild.json" (Get-QAHash "$source/prebuild.json")
    }
    $next=Read-QAVersion "$work/Windows/version.json" $key
    Assert-QAHash "$work/Windows/version.json" $signed.Version
    Assert-QAIdentity "$work/Windows" $next
    if ((Get-QABootstrapHash "$work/Windows") -ne $next.BootstrapHash) { throw 'Current bootstrap mismatch.' }
    }
    if ($old) {
        $last=@{}
        foreach ($sub in 'Windows/FPSGAME/Saved','Windows/Engine/Saved') {
            Save-QALocalTree $old $sub $work $receipt.Personal
        }
        foreach ($sub in 'Windows/FPSGAME/Saved','Windows/Engine/Saved') {
            Save-QALocalTree $old $sub '' $last
        }
        if ($last.Count -ne $receipt.Personal.Count) { throw 'Save set changed during activation.' }
        foreach ($name in $last.Keys) {
            if ($receipt.Personal[$name] -ne $last[$name]) { throw 'Save changed during activation.' }
        }
    }
    if ($existing) { $receipt.Previous=Get-QAPath $Root ('.work/Previous-'+$prior.Label+'-'+[guid]::NewGuid().ToString('N')) }
    Record-QASwitch 'Prepared'
    if ($PreserveOpenFolders) {
        Switch-QAOpenFolders
        Sync-QACurrentSymbols -Root $Root -Label $label
        return
    }
    if ($Promote) {
        # Leases allow delete sharing. Park the two gate files outside the
        # directories during rename so that neither game can start mid-switch.
        $previous=$receipt.Previous
        $srcGate=Get-QAPath $source "Windows/$qaGate"
        $dstGate=Get-QAPath $dest "Windows/$qaGate"
        $oldPark=Get-QAPath $work 'previous.session'
        $newPark=Get-QAPath $work 'next.session'
        $transferred=[Collections.Generic.List[string]]::new()
        $wasMoved=$false
        $isPlaced=$false
        try {
            [IO.File]::Move($dstGate,$oldPark)
            [IO.File]::Move($srcGate,$newPark)
            [IO.Directory]::Move($dest,$previous)
            $wasMoved=$true
            [IO.Directory]::Move($source,$dest)
            $isPlaced=$true
            foreach ($sub in 'Windows/FPSGAME/Saved','Windows/Engine/Saved') {
                $state=Get-QAPath $work $sub
                if ([IO.Directory]::Exists($state)) {
                    [IO.Directory]::Move($state,(Get-QAPath $dest $sub))
                    $transferred.Add($sub)
                }
            }
            foreach ($name in $receipt.Personal.Keys) {
                Assert-QAHash (Get-QAPath $dest $name) $receipt.Personal[$name]
            }
            Assert-QAHash "$dest/Windows/version.json" $signed.Version
            Assert-QAIdentity "$dest/Windows" $ver
            [IO.File]::Move($oldPark,(Get-QAPath $previous "Windows/$qaGate"))
            [IO.File]::Move($newPark,$dstGate)
        } catch {
            $failure=$_
            $oldRecovery=Get-QAPath $previous "Windows/$qaGate"
            if ($wasMoved -and ![IO.File]::Exists($oldPark) -and [IO.File]::Exists($oldRecovery)) {
                [IO.File]::Move($oldRecovery,$oldPark)
            }
            if ($isPlaced) {
                foreach ($sub in $transferred) {
                    [IO.Directory]::Move((Get-QAPath $dest $sub),(Get-QAPath $work $sub))
                }
                [IO.Directory]::Move($dest,$source)
            }
            if ($wasMoved) { [IO.Directory]::Move($previous,$dest) }
            if ([IO.File]::Exists($oldPark)) { [IO.File]::Move($oldPark,$dstGate) }
            if ([IO.File]::Exists($newPark)) { [IO.File]::Move($newPark,$srcGate) }
            Record-QASwitch 'SwitchFailed'
            throw $failure
        }
        Record-QASwitch 'Active'
        Sync-QACurrentSymbols -Root $Root -Label $label
        Write-Output "Active release $label at $dest\Windows\FPSGAME.exe. Saved files: $($receipt.Personal.Count). Receipt: $journal"
        return
    }
    if ($existing) { [IO.Directory]::Move($dest,$receipt.Previous) }
    try {
        [IO.Directory]::Move($work,$dest)
    } catch {
        if ($existing -and ![IO.Directory]::Exists($dest)) { [IO.Directory]::Move($receipt.Previous,$dest) }
        Record-QASwitch 'SwitchFailed'
        throw
    }
    Record-QASwitch 'Active'
    Sync-QACurrentSymbols -Root $Root -Label $label
    Write-Output "Active release $label at $dest\Windows\FPSGAME.exe. Personal files: $($receipt.Personal.Count). Receipt: $journal"
} finally {
    foreach ($lease in $leases) { $lease.Dispose() }
    if ($lock) { $lock.Dispose() }
    $key.Dispose()
}
