# Archives signed builds without enumerating player files. History has no delete mode.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$Number,
    [ValidateRange(0,999999)][int]$PatchFrom=0,
    [string]$Root='F:\FPSGAMEData\Builds\QA',
    [string]$ArchiveRoot=('Y:\'+[char]0x5907+[char]0x4efd+'\FPSGAME_QA_History'),
    [string]$BasePackage='',
    [string]$RestoreInto=''
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
. "$PSScriptRoot/Symbols.ps1"
$label=Get-QALabel $Number
$published=Get-QAPath $ArchiveRoot $label
$boot=@('QAUpdater/Apply-Patch.ps1','QAUpdater/Common.ps1','QAUpdater/hpatchz.exe',
    'QAUpdater/Publisher.xml','QAUpdater/HDiffPatch-LICENSE.txt','Update.cmd','QA-Readme.txt')
$reference=@{}
$referenceHash=''
$baseLabel=''
if ($RestoreInto) { $key=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml') }
else { $key=Get-QASigner $Root }

function Copy-QAArchiveMember([string]$Path,[string]$To,[string]$Expected) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($To))
    [IO.File]::Copy($Path,$To,$false)
    Assert-QAHash $To $Expected
}

function Assert-QAArchiveBuild([string]$Windows,$Ver) {
    Assert-QAIdentity $Windows $Ver
    if ((Get-QABootstrapHash $Windows) -ne $Ver.BootstrapHash -or
        [IO.File]::ReadAllText((Get-QAPath $Windows $qaGate)) -cne '1' -or
        [IO.Directory]::Exists((Get-QAPath $Windows 'QAUpdater/Active'))) {
        throw 'Build bootstrap or update transaction not ready.'
    }
}

try {
    if ($BasePackage) {
        # A single fully materialized historical backup, never another partial archive.
        $BasePackage=(Get-Item -LiteralPath $BasePackage).FullName
        $baseVersion=Get-QAPath $BasePackage 'Windows/version.json'
        $referenceHash=Get-QAHash $baseVersion
        $base=Read-QAVersion $baseVersion $key
        $baseLabel=$base.Label
        if ($base.Number -ge $Number) { throw 'Use an older full backup as the container source.' }
        foreach ($entry in $base.Files) {
            if ($entry.Path -match '^FPSGAME/Content/Paks/[^/]+\.(pak|ucas|utoc)$') {
                $reference["Windows/$($entry.Path)"]=$entry.Hash
            }
        }
    }

    if ($RestoreInto) {
        $index=Read-QASigned (Get-QAPath $published 'archive.json') $key 'Archive'
        if ($index.Label -cne $label -or $index.ReferenceHash -cne $referenceHash) {
            throw "Wrong archive or missing full backup. Expected $($index.ReferenceLabel)."
        }
        $dest=Get-QAPath $RestoreInto $label
        if (Test-Path -LiteralPath $dest) { throw "Refusing to overwrite $dest" }
        Assert-QARoom $dest ([long]($index.Members|Measure-Object Size -Sum).Sum)
        $work=New-QAWorkDir $RestoreInto $label
        foreach ($row in $index.Members) {
            $path=$row.Path
            if ($row.Shared) {
                if (!$reference.ContainsKey($path) -or $reference[$path] -ne $row.Hash) { throw "Invalid base member $path" }
                $inputFile=Get-QAPath $BasePackage $path
            } else { $inputFile=Get-QAPath $published "Payload/$path" }
            Copy-QAArchiveMember $inputFile (Get-QAPath $work $path) $row.Hash
        }
        Assert-QAHash "$work/Windows/version.json" $index.Manifest
        $ver=Read-QAVersion "$work/Windows/version.json" $key
        Assert-QAArchiveBuild "$work/Windows" $ver
        Assert-QAInstalled "$work/Windows" $ver
        [IO.Directory]::Move($work,$dest)
        Write-Output "Recovered signed baseline to $dest. No existing install modified."
        return
    }

    if ($PatchFrom -ge $Number -or (Test-Path -LiteralPath $published)) { throw 'Invalid history range or version already archived.' }
    $game=Get-QABuildRoot $Root $Number
    $release=[IO.Directory]::GetParent($game).FullName
    $versionPath=Get-QAPath $game 'version.json'
    $ver=Read-QAVersion $versionPath $key
    if ($ver.Label -cne $label) { throw 'Wrong release' }
    Assert-QAArchiveBuild $game $ver
    $members=[Collections.Generic.List[object]]::new()
    $sources=@{}
    function Add-QAArchiveMember([string]$Origin,[string]$Path,[string]$Hash='') {
        $file=Get-QAPath $Origin $Path
        if ($sources.ContainsKey($Path)) { throw "Duplicate member $Path" }
        $sources[$Path]=$file
        if (!$Hash) { $Hash=Get-QAHash $file }
        $members.Add([ordered]@{Path=$Path;Size=[IO.FileInfo]::new($file).Length;Hash=$Hash
            Shared=($reference.ContainsKey($Path) -and $reference[$Path] -eq $Hash)})
    }
    foreach ($entry in $ver.Files) { Add-QAArchiveMember $release "Windows/$($entry.Path)" $entry.Hash }
    foreach ($name in ($boot+@($qaGate,'version.json'))) { Add-QAArchiveMember $release "Windows/$name" }
    if ([IO.File]::Exists((Get-QAPath $release 'prebuild.json'))) {
        Add-QAArchiveMember $release 'prebuild.json'
    }
    foreach ($file in Get-ChildItem -LiteralPath (Get-QAPath $release 'Evidence') -File) {
        if ($file.Name -match '^(FPSGAME\.target|(?:ReferencedSet|plan|applied|map-inputs)\.txt|world-containers\.csv|(?:containers|inputs|scope-summary|code-inputs|input-receipt|code-release|stage-reuse|review|map-plan|map-stage|map-coverage|world-containers|world-catalogs|symbols)\.json|QA_[0-9]{6}-(Development|Code)-[0-9]{8}-[0-9]{6}\.log)$') {
            Add-QAArchiveMember $release "Evidence/$($file.Name)"
        }
    }
    if ($Number -eq 1 -and [IO.File]::Exists("$Root/CodeBases/$label/input-receipt.json")) {
        foreach ($leaf in @('input-receipt.json','code-inputs.json')) { Add-QAArchiveMember $Root "CodeBases/$label/$leaf" }
    }
    if ($PatchFrom) {
        $patchName=(Get-QALabel $PatchFrom)+'_to_'+$label
        $path="Patches/$patchName"
        $doc=Read-QASigned (Get-QAPath $Root "$path/patch.json") $key 'Patch'
        if ($doc.Label -cne $patchName -or $doc.From -ne $PatchFrom -or $doc.To -ne $Number -or
            $doc.Target -ne (Get-QAHash $versionPath)) { throw 'Inconsistent patch.' }
        Assert-QAHash (Get-QAPath (Get-QABuildRoot $Root $PatchFrom) 'version.json') $doc.Source
        Add-QAArchiveMember $Root "$path/patch.json"
        Add-QAArchiveMember $Root "$path/version.json" $doc.Target
        foreach ($blob in $doc.Blobs) { Add-QAArchiveMember $Root "$path/$([int]$blob.Index).bin" $blob.Hash }
    }
    [long]$bytes=0
    foreach ($row in $members) { if (!$row.Shared) { $bytes += $row.Size } }
    Assert-QARoom $ArchiveRoot $bytes
    [void][IO.Directory]::CreateDirectory($ArchiveRoot)
    $work=Get-QAPath $ArchiveRoot ('.partial-'+$label+'-'+[guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($work)
    Write-Output "Archiving $label, $bytes new bytes. Checking referenced containers on the backup drive."
    $shared=0
    foreach ($row in $members) {
        $sourceFile=$sources[$row.Path]
        if ($row.Shared) {
            $target=Get-QAPath $BasePackage $row.Path
            if ([IO.FileInfo]::new($target).Length -ne $row.Size) { throw "Reference changed: $target" }
            Assert-QAHash $target $row.Hash
            $shared++
        } else {
            Copy-QAArchiveMember $sourceFile (Get-QAPath $work "Payload/$($row.Path)") $row.Hash
        }
        if ($shared -gt 0 -and $row.Shared -and ($shared % 20 -eq 0)) { Write-Output "$shared reference containers verified" }
    }
    $index=[ordered]@{
        Product='FPSGAME-Win64-QA'; Format=1; Kind='Archive'; Label=$label
        ReferenceHash=$referenceHash; ReferenceLabel=$baseLabel; ReferenceHint=$BasePackage
        Manifest=(Get-QAHash $versionPath); PatchFrom=$PatchFrom; StoredBytes=$bytes
        SharedCount=$shared; Members=$members.ToArray()
    }
    Write-QASigned "$work/archive.json" $key $index
    $read=Read-QASigned "$work/archive.json" $key 'Archive'
    if ($read.Members.Count -ne $members.Count -or $read.Manifest -ne (Get-QAHash "$work/Payload/Windows/version.json")) {
        throw 'Incomplete archive.'
    }
    [IO.Directory]::Move($work,$published)
    Archive-QASymbols -Root $Root -ArchiveRoot $ArchiveRoot -Label $label
    Write-Output "$published : $($members.Count) verified, $shared referenced, $bytes new bytes."
} finally { $key.Dispose() }
