# Explicit fallback for a shell holding directory handles open. Same-volume
# rename only. Both QA.session leases and the Current lock are owned by caller.
# No file under Saved is a member of the transaction, even if listed in an index.
function Get-QASwitchFiles([string]$Folder,$Index,[bool]$PlayerFiles) {
    $expect=@{}
    foreach ($row in $Index.Members) {
        $name=[string]$row.Path
        if ($name -like 'Patches/*') {continue}
        if ($name -notmatch '^(Windows/|Evidence/|prebuild\.json$)' -or
            $name -match '(^|/)(Saved|SaveGames?|UserData|Profiles|Screenshots|Crashes|Logs|QAUpdater/Active)(/|$)|\.(sav|savbak|dmp)$' -or
            $expect.ContainsKey($name)) {throw "Unsafe rotation member $name"}
        $expect[$name]=$row
    }
    if (!$expect.ContainsKey("Windows/$qaGate")) {throw 'Missing session file in archive.'}
    $names=[Collections.Generic.List[string]]::new()
    foreach ($f in Get-ChildItem -LiteralPath $Folder -Force -Recurse) {
        if ($f.LinkType -or ($f.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw "Link in rotation: $($f.Name)"}
        if ($f.PSIsContainer) {continue}
        $rel=$f.FullName.Substring($Folder.Length+1).Replace('\','/')
        if ($PlayerFiles -and $rel -match '^Windows/(Engine|FPSGAME)/Saved/') {continue}
        if (!$expect.ContainsKey($rel) -or $expect[$rel].Size -ne $f.Length) {throw "Unrecognized rotation file $rel"}
        if ($rel -ne "Windows/$qaGate") {
            # Candidate hashes were already checked immediately before the lease.
            if ($PlayerFiles) {Assert-QAHash $f.FullName $expect[$rel].Hash}
            $names.Add($rel)
        }
        $expect.Remove($rel)
    }
    if ($expect.Count -or !$names.Contains('Windows/FPSGAME.exe')) {throw 'Incomplete release roster.'}
    return $names.ToArray()
}

function Move-QAVerifiedMember([string]$From,[string]$To,[string]$Rel) {
    $a=Get-QAPath $From $Rel
    $b=Get-QAPath $To $Rel
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($b))
    # Reject collisions instead of replacing any unrelated file.
    [IO.File]::Move($a,$b)
}

function Switch-QAOpenFolders {
    $outgoing=@(Get-QASwitchFiles $dest $priorIndex $true)
    $incoming=@(Get-QASwitchFiles $source $index $false)
    $outgoing=@('Windows/FPSGAME.exe')+@($outgoing|Where-Object {$_ -ne 'Windows/FPSGAME.exe'})
    $incoming=@($incoming|Where-Object {$_ -ne 'Windows/FPSGAME.exe'})+@('Windows/FPSGAME.exe')
    $previous=$receipt.Previous
    $empty=Get-QAPath $work 'ReleasedFolders'
    if ((Test-Path -LiteralPath $previous) -or (Test-Path -LiteralPath $empty)) {throw 'Recovery path exists'}
    $dstGate=Get-QAPath $dest "Windows/$qaGate"
    $srcGate=Get-QAPath $source "Windows/$qaGate"
    $oldPark=Get-QAPath $work 'previous.session'
    $newPark=Get-QAPath $work 'next.session'
    $plan=Get-QAPath $work 'rotation.json'
    [ordered]@{From=$dest;Previous=$previous;Source=$source;Empty=$empty;Outgoing=$outgoing;Incoming=$incoming} |
        ConvertTo-Json -Depth 4|Set-Content -LiteralPath $plan -Encoding UTF8
    $receipt['RotationPlan']=$plan
    $receipt['RotationHash']=Get-QAHash $plan
    $parked=0
    $placed=0
    $movedEmpty=$false
    $oldReady=$false
    $rollbackGate=Get-QAPath $previous "Windows/$qaGate"
    Record-QASwitch 'ParkingFiles'
    try {
        [IO.File]::Move($dstGate,$oldPark)
        [IO.File]::Move($srcGate,$newPark)
        foreach ($name in $outgoing) {
            Move-QAVerifiedMember $dest $previous $name
            $parked++
        }
        Record-QASwitch 'PlacingFiles'
        foreach ($name in $incoming) {
            Move-QAVerifiedMember $source $dest $name
            $placed++
        }
        foreach ($name in $receipt.Personal.Keys) {
            Assert-QAHash (Get-QAPath $dest $name) $receipt.Personal[$name]
        }
        Assert-QAHash "$dest/Windows/version.json" $signed.Version
        Assert-QAIdentity "$dest/Windows" $ver
        Assert-QAHash "$previous/Windows/version.json" $oldManifest
        if (@(Get-ChildItem -LiteralPath $source -Recurse -Force|Where-Object {
            !$_.PSIsContainer -or $_.LinkType -or ($_.Attributes -band [IO.FileAttributes]::ReparsePoint)
        }).Count) {throw 'Numbered candidate still has files'}
        # Only the now-empty candidate tree leaves the release namespace.
        if ([IO.Path]::GetFullPath($source) -ine (Get-QAPath $Root $label) -or
            [IO.Path]::GetDirectoryName($empty) -ine $work) {throw 'Unexpected release directory'}
        [IO.Directory]::Move($source,$empty)
        $movedEmpty=$true
        [IO.File]::Move($oldPark,$rollbackGate)
        $oldReady=$true
        [IO.File]::Move($newPark,$dstGate)
    } catch {
        $failure=$_
        # A failed reversal must leave startup disabled and all recovery paths intact.
        if ($oldReady) {[IO.File]::Move($rollbackGate,$oldPark)}
        if ($movedEmpty) {[IO.Directory]::Move($empty,$source)}
        for ($n=$placed-1;$n -ge 0;$n--) {Move-QAVerifiedMember $dest $source $incoming[$n]}
        for ($n=$parked-1;$n -ge 0;$n--) {Move-QAVerifiedMember $previous $dest $outgoing[$n]}
        if ([IO.File]::Exists($oldPark)) {[IO.File]::Move($oldPark,$dstGate)}
        if ([IO.File]::Exists($newPark)) {[IO.File]::Move($newPark,$srcGate)}
        Record-QASwitch 'SwitchFailed'
        throw $failure
    }
    Record-QASwitch 'Active'
    Write-Output "Active release $label at $dest\Windows\FPSGAME.exe. In-place personal files: $($receipt.Personal.Count). Receipt: $journal"
}
