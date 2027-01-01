# Shared by Windows PowerShell 5.1 on the player's PC and the build tools.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$qaUtf8 = [Text.UTF8Encoding]::new($false, $true)
$qaMarker = 'FPSGAME/Binaries/Win64/FPSGAME.qa'
$qaGate = 'FPSGAME/Binaries/Win64/QA.session'
$qaPatchHash = '9703C694B5955C576D9F0E26E98B60941F0BBB53B382B1F1988D75D461E580CB'

function Get-QAHash([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        $sha = [Security.Cryptography.SHA256]::Create()
        try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
        finally { $sha.Dispose() }
    } finally { $stream.Dispose() }
}

function Assert-QAHash([string]$Path, [string]$Expected) {
    if ($Expected -notmatch '^[0-9a-f]{64}$' -or (Get-QAHash $Path) -ne $Expected) {
        throw "SHA-256 mismatch: $Path"
    }
}

function Get-QALabel([int]$Number) {
    if ($Number -lt 1 -or $Number -gt 999999) { throw 'QA number must be 1..999999.' }
    return ('QA_{0:D6}' -f $Number)
}

function Assert-QANoLink([string]$Path) {
    try { $attrs = [IO.File]::GetAttributes($Path) }
    catch [IO.FileNotFoundException] { return }
    catch [IO.DirectoryNotFoundException] { return }
    if (($attrs -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "Links and cloud placeholders are not supported: $Path"
    }
}

function Get-QAPath([string]$Root, [string]$Relative) {
    $p = [IO.Path]::GetFullPath($Root)
    Assert-QANoLink $p
    foreach ($part in $Relative.Split('/')) {
        if (!$part -or $part -match '[\\:*?"<>|\x00-\x1f]|[ .]$|^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\.|$)') {
            throw "Invalid path component: $Relative"
        }
        $p = [IO.Path]::Combine($p,$part)
        Assert-QANoLink $p
    }
    return $p
}

function Assert-QAManaged([string]$Name) {
    # Reject user data even when listed by a signed manifest. All paths use '/'.
    # The Win64 bootstrap stages third-party license notices next to FPSGAME.exe.
    if ($Name -notmatch '^(FPSGAME\.exe$|NOTICES\.txt$|Manifest_[a-z0-9_-]+\.txt$|(?:Engine|FPSGAME)/)' -or
        $Name -match '(^|/)(Saved|SaveGames?|Autosaves|UserData|Profiles|Screenshots|Crashes|Logs|QAUpdater)(/|$)|\.(sav|savbak|pdb|dmp|log|bak|tmp)$' -or
        $Name -eq $qaGate) {
        throw "Not a distributable game file: $Name"
    }
}

function Get-QAPublicKey([string]$Path) {
    $rsa = [Security.Cryptography.RSACryptoServiceProvider]::new()
    $rsa.PersistKeyInCsp = $false
    $rsa.FromXmlString([IO.File]::ReadAllText($Path))
    if (!$rsa.PublicOnly -or $rsa.KeySize -lt 3072) { throw 'Invalid QA signing identity.' }
    return $rsa
}

function Read-QASigned([string]$Path, $Key, [string]$Kind) {
    if ([IO.FileInfo]::new($Path).Length -gt 64MB) { throw "Oversize metadata: $Path" }
    $envelope = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($Path,$qaUtf8))
    $bytes = [Convert]::FromBase64String($envelope.Payload)
    if (!$Key.VerifyData($bytes,'SHA256',[Convert]::FromBase64String($envelope.Signature))) {
        throw "Unsigned or damaged QA metadata: $Path"
    }
    $data = ConvertFrom-Json -InputObject ($qaUtf8.GetString($bytes))
    if ($data.Kind -cne $Kind -or $data.Format -ne 1 -or $data.Product -cne 'FPSGAME-Win64-QA' -or
        $data.Label -cne $envelope.Label) { throw "Wrong QA document: $Path" }
    return $data
}

function Assert-QAContainerPairs($Entries, $ByPath) {
    $hasIoStore = $false
    foreach ($entry in $Entries) {
        $name = $entry.Path
        if ($name -notmatch '\.(utoc|ucas)$') { continue }
        if ($entry.Size -le 0) { throw "Empty IoStore file: $name" }
        if ($name -match '\.utoc$') {
            if (!$ByPath.ContainsKey(($name -replace '\.utoc$','.ucas'))) {
                throw "Missing data container for $name"
            }
            if ($name -match '^FPSGAME/Content/Paks/pakchunk\d+') { $hasIoStore = $true }
        } elseif (!$ByPath.ContainsKey(($name -replace '\.ucas$','.utoc'))) {
            # Additional IoStore partitions share the base index. Require a contiguous series.
            if ($name -notmatch '^(.+)_s([1-9]\d*)\.ucas$') { throw "Orphan IoStore file: $name" }
            $base = $Matches[1]
            $index = [int]$Matches[2]
            $prior = if ($index -eq 1) { "$base.ucas" } else { "$($base)_s$($index-1).ucas" }
            if (!$ByPath.ContainsKey("$base.utoc") -or !$ByPath.ContainsKey($prior)) {
                throw "Orphan IoStore partition: $name"
            }
        }
    }
    if (!$hasIoStore) { throw 'Archive has no chunked project IoStore data.' }
}

function Read-QAVersion([string]$Path, $Key) {
    $v = Read-QASigned $Path $Key 'Build'
    if ($v.Label -cne (Get-QALabel $v.Number) -or $v.Id -cnotmatch '^[0-9a-f]{32}$' -or
        [int]$v.Protocol -lt 1 -or [int]$v.SaveFamily -lt 1 -or $v.Updater -ne 1) {
        throw 'Unsupported QA version.'
    }
    $files = @{}
    foreach ($entry in $v.Files) {
        $name = [string]$entry.Path
        Assert-QAManaged $name
        if ($files.ContainsKey($name) -or $entry.Hash -notmatch '^[0-9a-f]{64}$' -or [long]$entry.Size -lt 0) {
            throw "Invalid inventory entry: $name"
        }
        $files[$name] = $entry
    }
    foreach ($name in @('FPSGAME.exe','FPSGAME/Binaries/Win64/FPSGAME.exe',$qaMarker)) {
        if (!$files.ContainsKey($name)) { throw "Incomplete QA inventory: $name" }
    }
    Assert-QAContainerPairs $v.Files $files
    return $v
}

function Get-QAIdentity($Version) {
    return ('FPSQA1.{0}.{1}.{2}.{3}' -f $Version.Number,$Version.Protocol,$Version.SaveFamily,$Version.Id)
}

function Assert-QAContainers([string]$Folder, $Known) {
    foreach ($file in [IO.Directory]::EnumerateFileSystemEntries($Folder)) {
        Assert-QANoLink $file
        if ([IO.Directory]::Exists($file)) { Assert-QAContainers $file $Known }
        elseif ($file -match '\.(pak|utoc|ucas|sig)$' -and !$Known.ContainsKey($file)) {
            throw "Unmanaged container in game directory: $file"
        }
    }
}

function Assert-QAIdentity([string]$Root, $Version) {
    $path = Get-QAPath $Root $qaMarker
    if (![IO.File]::Exists($path) -or [IO.FileInfo]::new($path).Length -gt 127 -or
        [IO.File]::ReadAllText($path) -cne (Get-QAIdentity $Version)) {
        throw 'QA network stamp does not match the signed build.'
    }
}

function Assert-QAInstalled([string]$Root, $Version) {
    $known = @{}
    foreach ($entry in $Version.Files) {
        $path = Get-QAPath $Root $entry.Path
        if (![IO.File]::Exists($path) -or [IO.FileInfo]::new($path).Length -ne $entry.Size) {
            throw "Missing or changed file: $path"
        }
        Assert-QAHash $path $entry.Hash
        $known[$path] = $true
    }
    Assert-QAIdentity $Root $Version
    # Untracked containers can override delivered content. Do not remove them.
    $paks = Get-QAPath $Root 'FPSGAME/Content/Paks'
    Assert-QAContainers $paks $known
}

function Get-QAChanges($From, $To) {
    if ($To.Number -le $From.Number -or $From.Id -eq $To.Id -or $From.SaveFamily -ne $To.SaveFamily -or
        $From.Updater -ne $To.Updater -or $From.BootstrapHash -ne $To.BootstrapHash) {
        throw 'Updates must move forward within the same save family and updater generation.'
    }
    # Manifest order, not machine locale, defines the restartable transaction order.
    $remaining = @{}
    foreach ($entry in $To.Files) { $remaining[$entry.Path] = $entry }
    $index = 0
    foreach ($old in $From.Files) {
        $new = $remaining[$old.Path]
        $remaining.Remove($old.Path)
        if ($new -and $new.Path -cne $old.Path) { throw "Case-only rename: $($old.Path)" }
        if ($new -and $new.Hash -eq $old.Hash) { continue }
        [pscustomobject]@{Index=$index; Path=$old.Path; Before=$old; After=$new}
        $index++
    }
    foreach ($new in $To.Files) {
        if ($remaining.ContainsKey($new.Path)) {
            [pscustomobject]@{Index=$index; Path=$new.Path; Before=$null; After=$new}
            $index++
        }
    }
}

function Get-QABootstrapHash([string]$Root) {
    $hashes = foreach ($name in @('Update.cmd','QA-Readme.txt','QAUpdater/Common.ps1','QAUpdater/Apply-Patch.ps1',
        'QAUpdater/hpatchz.exe','QAUpdater/Publisher.xml','QAUpdater/HDiffPatch-LICENSE.txt')) {
        Get-QAHash (Get-QAPath $Root $name)
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($qaUtf8.GetBytes(($hashes -join ':')))).Replace('-','') }
    finally { $sha.Dispose() }
}
