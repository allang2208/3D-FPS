# Developer only. Do not copy this script, build evidence, or signing keys into Windows/.
. "$PSScriptRoot/Common.ps1"

function New-QAWorkDir([string]$Root, [string]$Label) {
    if (![IO.Path]::IsPathRooted($Root) -or $Root -notmatch '^[a-zA-Z]:[\\/]') {
        throw 'Use an absolute local QA builds directory.'
    }
    $dir = Get-QAPath $Root ('.work/' + $Label + '-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($dir)
    return $dir
}

function Get-QASigner([string]$Root, [switch]$FirstBuild) {
    # Named, non-exportable key in this developer's Windows user key store.
    $pin = Get-QAPath $Root 'Publisher.xml'
    $exists = [IO.File]::Exists($pin)
    if (!$exists -and !$FirstBuild) { throw 'The original QA publisher is required.' }
    $options = [Security.Cryptography.CspParameters]::new(24)
    $options.KeyContainerName = 'FPSGAME-FriendQA-Publisher-v1'
    # Non-exportability is fixed at creation. Opening an existing key rejects creation flags.
    if ($exists) { $options.Flags = [Security.Cryptography.CspProviderFlags]::UseExistingKey }
    else { $options.Flags = [Security.Cryptography.CspProviderFlags]::UseNonExportableKey }
    $rsa = [Security.Cryptography.RSACryptoServiceProvider]::new(3072,$options)
    $rsa.PersistKeyInCsp = $true
    $xml = $rsa.ToXmlString($false)
    if (!$exists) {
        $tmp = "$pin.$([guid]::NewGuid().ToString('N'))"
        [IO.File]::WriteAllText($tmp,$xml,$qaUtf8)
        [IO.File]::Move($tmp,$pin)
    }
    if ([IO.File]::ReadAllText($pin) -cne $xml) { throw 'QA publisher differs from the original publisher.' }
    return $rsa
}

function Write-QASigned([string]$Path, $Key, $Document) {
    $raw = $qaUtf8.GetBytes(($Document | ConvertTo-Json -Depth 10 -Compress))
    $envelope = [ordered]@{
        Label = $Document.Label
        Payload = [Convert]::ToBase64String($raw)
        Signature = [Convert]::ToBase64String($Key.SignData($raw,'SHA256'))
    }
    [IO.File]::WriteAllText($Path,($envelope | ConvertTo-Json -Compress),$qaUtf8)
}

function Get-QATools([string]$Cache) {
    $dir = Get-QAPath $Cache 'HDiffPatch-5.1.3'
    [void][IO.Directory]::CreateDirectory($dir)
    $zip = Get-QAPath $dir 'windows64.zip'
    $license = Get-QAPath $dir 'LICENSE'
    $expected = '77F141386E5D8F785C1C846E10FBBC19B6C05AA00E3F59CC44670FB3F0E2AE94'
    $notice = '220585B1CF75FBF27B3E3CA041064E34062DF266AF5335983FFF896E9F5527E7'
    $urls = @{
        'windows64.zip' = @('https://github.com/sisong/HDiffPatch/releases/download/v5.1.3/hdiffpatch_v5.1.3_bin_windows64.zip',$expected)
        'LICENSE' = @('https://raw.githubusercontent.com/sisong/HDiffPatch/v5.1.3/LICENSE',$notice)
    }
    foreach ($name in $urls.Keys) {
        $file = Get-QAPath $dir $name
        if (![IO.File]::Exists($file)) {
            $temp = "$file.$([guid]::NewGuid().ToString('N'))"
            Invoke-WebRequest -UseBasicParsing -Uri $urls[$name][0] -OutFile $temp -TimeoutSec 120
            Assert-QAHash $temp $urls[$name][1]
            [IO.File]::Move($temp,$file)
        }
        Assert-QAHash $file $urls[$name][1]
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
        $hashes = @{'hdiffz.exe'='F5ED7AC622A2DAF4A31CC21FFA8EA1717F92323E79EF5AE695C5C9238A282F52'; 'hpatchz.exe'=$qaPatchHash}
        foreach ($name in $hashes.Keys) {
            $file = Get-QAPath $dir $name
            if (![IO.File]::Exists($file)) {
                $temp = "$file.$([guid]::NewGuid().ToString('N'))"
                [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry("windows64/$name"),$temp)
                Assert-QAHash $temp $hashes[$name]
                [IO.File]::Move($temp,$file)
            }
            Assert-QAHash $file $hashes[$name]
        }
    } finally { $archive.Dispose() }
    return $dir
}

function Get-QAInventory([string]$Root, [string]$Relative = '') {
    $parent = if ($Relative) { Get-QAPath $Root $Relative } else { $Root }
    foreach ($child in [IO.Directory]::EnumerateFileSystemEntries($parent)) {
        Assert-QANoLink $child
        $name = [IO.Path]::GetFileName($child)
        if ($Relative) { $name = "$Relative/$name" }
        if ([IO.Directory]::Exists($child)) {
            if ($name -match '(^|/)(Saved|SaveGames?|UserData|Autosaves|Logs|Crashes)$') {
                throw "User data found in UAT output: $name"
            }
            Get-QAInventory $Root $name
        } else {
            Assert-QAManaged $name
            [pscustomobject]@{Path=$name; Size=[IO.FileInfo]::new($child).Length; Hash=(Get-QAHash $child)}
        }
    }
}

function Get-QACurrentVersion([string]$Root) {
    $dir=Get-QAPath $Root 'Current'
    if (![IO.Directory]::Exists($dir)) { return }
    $public=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml')
    try {
        $game=Get-QAPath $dir 'Windows'
        $current=Read-QAVersion (Get-QAPath $game 'version.json') $public
        Assert-QAIdentity $game $current
        return $current
    } finally { $public.Dispose() }
}

function Get-QAReleaseRoot([string]$Root,[int]$Number) {
    $label=Get-QALabel $Number
    $numbered=Get-QAPath $Root $label
    $current=Get-QACurrentVersion $Root
    if ($current -and $current.Number -eq $Number) {
        $active=Get-QAPath $Root 'Current'
        if ([IO.Directory]::Exists($numbered)) {
            Assert-QAHash (Get-QAPath $numbered 'Windows/version.json') (Get-QAHash (Get-QAPath $active 'Windows/version.json'))
        }
        return $active
    }
    if (![IO.Directory]::Exists($numbered)) {
        throw "No local signed release $label. Restore its archive before selecting it as input."
    }
    return $numbered
}

function Get-QABuildRoot([string]$Root, [int]$Number) {
    return Get-QAPath (Get-QAReleaseRoot $Root $Number) 'Windows'
}

# Historical builds remain restorable, but a new candidate cannot inherit
# a map-only proof: raw PNG/JPG membership alone is not a native UI export.
function Assert-QAVillageIconCoverage([string]$Evidence) {
    $path=Get-QAPath $Evidence 'world-containers.json'
    if (![IO.File]::Exists($path)) {throw 'No verified UI inventory. Use a full QA cook.'}
    $doc=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    if (!$doc.PSObject.Properties['villageUI']) {throw 'Baseline predates village icon coverage. Use a full QA cook.'}
    $art=$doc.villageUI
    if ($art.schema -ne 1 -or $art.images -lt 1 -or $art.missing.Count -or
        $art.counts.project -lt 24 -or $art.counts.plate -lt 9 -or $art.counts.track -lt 37 -or
        $art.counts.ammo -lt 1 -or $art.counts.crop -lt 4 -or $art.counts.elixir -lt 3 -or
        $art.counts.cost -lt 4 -or $art.counts.fallback -lt 1) {
        throw 'Incomplete village or outpost UI. Do not sign.'
    }
    Assert-QAHash (Get-QAPath $Evidence 'inputs.json') $art.scopeInputs
    if (!$doc.PSObject.Properties['interfaceArt']) {
        throw 'No verified HUD, weapon, inventory, shop and skill coverage. A full QA cook is required.'
    }
    $ui=$doc.interfaceArt
    if ($ui.schema -ne 1 -or $ui.scopeInputs -ne $art.scopeInputs -or $ui.missing.Count -or
        $ui.raw -lt 1 -or $ui.native -lt 1 -or $ui.tables -lt 1 -or $ui.items -lt 1 -or
        $ui.gunCategories -lt 1 -or $ui.families.hud -lt 1 -or $ui.families.attachments -lt 1 -or
        $ui.families.inventory -lt 1 -or $ui.families.skills -lt 1) {
        throw 'Incomplete interface artwork coverage. Do not sign.'
    }
    Write-Host "Interface verified: $($ui.raw) raw images, $($ui.native) native assets and $($ui.tables) catalogs."
    Write-Host "Village and outpost UI verified: $($art.images) unique textures and matching raw images."
}

# Only call after the package ticket has produced independent Windows files,
# validated the source snapshot and retained all Cook, map and stage receipts.
function Complete-QARelease {
    param([string]$Root,[string]$EngineRoot,[int]$Number,[int]$Protocol,[int]$SaveFamily,
          [string]$work,[string]$tools,$key,$prior,[int]$ReuseFrom,[int]$CodeFrom,
          [bool]$LocalCandidate)
    $label=Get-QALabel $Number
    $publish=Get-QAPath $Root $label
    if (Test-Path -LiteralPath $publish) {throw "Refusing to replace an existing release: $label"}
    $receipt = ConvertFrom-Json -InputObject ([IO.File]::ReadAllText("$work/Evidence/FPSGAME.target"))
    if ($receipt.Configuration -ne 'Development' -or $receipt.Platform -ne 'Win64' -or
        !@($receipt.AdditionalProperties | Where-Object { $_.Name -eq 'FPSGAMEFriendQA' -and $_.Value -eq '1' }).Count) {
        throw 'QA build identity is absent from the Game target receipt.'
    }
    $game = Get-QAPath $work 'Windows'
    if ($LocalCandidate -and ![IO.File]::Exists("$work/Evidence/world-catalogs.json")) {
        throw 'Missing independent IoStore or dungeon catalog check.'
    }
    Assert-QAVillageIconCoverage (Get-QAPath $work 'Evidence')
    # Verify the exact archive being signed, including any frozen code-only base.
    $mapScope = (Get-Content -Raw -LiteralPath "$work/Evidence/scope-summary.json" | ConvertFrom-Json).scope
    Confirm-FpsRuntimeMaps -EngineRoot $EngineRoot -OutFile "$work/Evidence/map-coverage.json" -Referenced "$work/Evidence/ReferencedSet.txt" -Manifest "$game/Manifest_UFSFiles_Win64.txt" -Native "$work/Evidence/map-inputs.txt" -Scope $mapScope
    $version = [ordered]@{
        Product='FPSGAME-Win64-QA'; Format=1; Kind='Build'; Label=$label; Number=$Number
        Id=[guid]::NewGuid().ToString('N'); Protocol=$Protocol; SaveFamily=$SaveFamily; Updater=1
        BuiltUtc=[datetime]::UtcNow.ToString('o')
    }
    $stamp = Get-QAPath $game $qaMarker
    if ([IO.File]::Exists($stamp)) { throw 'Unexpected release marker in the archive.' }
    [IO.File]::WriteAllText($stamp,(Get-QAIdentity $version),$qaUtf8)
    $files = @(Get-QAInventory $game | Sort-Object Path)
    $version.Files = $files
    $containers = @($files | Where-Object { $_.Path -match '^FPSGAME/Content/Paks/.+\.(pak|ucas|utoc)$' })
    $byPath = @{}
    foreach ($file in $files) {
        if ($byPath.ContainsKey($file.Path)) { throw "Duplicate file in Windows archive: $($file.Path)" }
        $byPath[$file.Path]=$file
    }
    foreach ($required in @('FPSGAME.exe','FPSGAME/Binaries/Win64/FPSGAME.exe','Engine/Extras/Redist/en-us/vc_redist.x64.exe')) {
        if (!$byPath.ContainsKey($required)) { throw "Required QA file is missing: $required" }
    }
    # Never publish a monolithic fallback or orphaned indexes as a chunked build.
    foreach ($family in @('0','1','1[0-3]|2[12]','4[0-2]','10[0-2]','23[01]')) {
        if (!@($containers | Where-Object { $_.Path -match "/pakchunk($family)[-.].*\.(utoc|pak)$" -and $_.Size -gt 0 }).Count) {
            throw "Missing chunk family $family. Check cooker manifests and DefaultPakFileRules.ini."
        }
    }
    Assert-QAContainerPairs $files $byPath
    if ($ReuseFrom) {
        $stage = Get-Content -LiteralPath "$work/Evidence/stage-reuse.json" -Raw | ConvertFrom-Json
        if ($LocalCandidate -and (!$stage.independent -or $stage.sharedContainers -ne 0)) { throw 'Unsafe shared files on local update.' }
        if ($stage.baseId -ne $prior.Id -or $stage.files.Count + 1 -ne $files.Count) { throw 'Staging receipt mismatch.' }
        foreach ($file in $stage.files) {
            if (!$byPath.ContainsKey($file.Path) -or $byPath[$file.Path].Hash -ne $file.Hash) {
                throw "Staged content differs from current cook: $($file.Path)"
            }
        }
    }
    $containers | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$work/Evidence/containers.json" -Encoding UTF8
    $updater = Get-QAPath $game 'QAUpdater'
    [void][IO.Directory]::CreateDirectory($updater)
    foreach ($name in @('Apply-Patch.ps1','Common.ps1')) { [IO.File]::Copy("$PSScriptRoot/$name","$updater/$name") }
    [IO.File]::Copy("$PSScriptRoot/Update.cmd","$game/Update.cmd")
    [IO.File]::Copy("$PSScriptRoot/QA-Readme.txt","$game/QA-Readme.txt")
    [IO.File]::Copy("$tools/hpatchz.exe","$updater/hpatchz.exe")
    [IO.File]::Copy("$tools/LICENSE","$updater/HDiffPatch-LICENSE.txt")
    [IO.File]::Copy("$Root/Publisher.xml","$updater/Publisher.xml")
    [IO.File]::WriteAllText((Get-QAPath $game $qaGate),'1',$qaUtf8)
    $version.BootstrapHash = Get-QABootstrapHash $game
    if ($CodeFrom) {
        $changes = @(Get-QAChanges $prior $version)
        if ($changes.Count -ne 2 -or $changes.Path -notcontains $qaMarker -or
            $changes.Path -notcontains 'FPSGAME/Binaries/Win64/FPSGAME.exe' -or
            @($changes | Where-Object { !$_.Before -or !$_.After }).Count) {
            throw 'Only the game binary and QA marker may differ in a code-only release.'
        }
    }
    Write-QASigned "$game/version.json" $key $version
    Write-QAInputReceipt $key $label "$work/Evidence" "$work/Evidence" "$game/version.json"
    $signed = Read-QAVersion "$game/version.json" $key
    Assert-QAIdentity $game $signed
    [IO.Directory]::Move($work,$publish)
    Write-Output "Signed candidate: $publish\Windows. For local play use Set-QACurrent.ps1 -Number $Number."
    Write-Output ("{0} files, {1:N2} GiB. Network {2}, save family {3}." -f $files.Count,(($files | Measure-Object Size -Sum).Sum/1GB),$Protocol,$SaveFamily)
}
