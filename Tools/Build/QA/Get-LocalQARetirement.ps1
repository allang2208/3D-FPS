# Read-only single-release inventory. Returns evidence, never retires files.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$Number,
    [Parameter(Mandatory)][ValidateSet('Previous','Stage')][string]$Group,
    [string]$Root='F:\FPSGAMEData\Builds\QA',
    [string]$ArchiveRoot=('Y:\'+[char]0x5907+[char]0x4efd+'\FPSGAME_QA_History')
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"

function Assert-LocalTree([string]$Path) {
    $item=Get-Item -LiteralPath $Path -Force
    if (!$item.PSIsContainer -or $item.FullName -ine [IO.Path]::GetFullPath($Path)) {throw "Unexpected path: $Path"}
    while ($item) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw "Redirected directory: $Path"}
        $item=$item.Parent
    }
}

function Get-ArchivedProof([string]$Label) {
    $dir=Get-QAPath $ArchiveRoot $Label
    $proof=Read-QASigned (Get-QAPath $dir 'archive.json') $publicKey 'Archive'
    if ($proof.Label -cne $Label) {throw "Wrong archive name: $Label"}
    $payload=Get-QAPath $dir 'Payload'
    Assert-QAHash (Get-QAPath $payload 'Windows/version.json') $proof.Manifest
    $shared=$null
    if ($proof.SharedCount -gt 0) {
        if ($proof.ReferenceLabel -cnotmatch '^QA_[0-9]{6}$') {throw 'Missing baseline'}
        $shared=Get-QAPath $ArchiveRoot "$($proof.ReferenceLabel)/Payload"
        Assert-QAHash (Get-QAPath $shared 'Windows/version.json') $proof.ReferenceHash
        $base=Read-QAVersion (Get-QAPath $shared 'Windows/version.json') $publicKey
        if ($base.Label -cne $proof.ReferenceLabel) {throw 'Wrong full baseline'}
    }
    $members=@{}
    foreach ($row in $proof.Members) {
        if ($row.Path -like 'Patches/*') {continue}
        if ($members.ContainsKey($row.Path)) {throw 'Duplicate archive member'}
        $location=if ($row.Shared) {$shared} else {$payload}
        if (!$location) {throw 'No shared container source'}
        $members[$row.Path]=@{Size=$row.Size;Hash=$row.Hash;File=(Get-QAPath $location $row.Path)}
    }
    return $members
}

$Root=[IO.Path]::GetFullPath($Root)
Assert-LocalTree $Root
$current=Get-QAPath $Root 'Current'
$game=Get-QAPath $current 'Windows'
$label=Get-QALabel $Number
$publicKey=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml')
try {
    $v=Get-QACurrentVersion $Root
    if (!$v -or $v.Label -cne $label) {throw "Current is not $label"}
    $ev=Read-QAInputReceipt $publicKey $Root $label
    Assert-QAVillageIconCoverage $ev
    $versionHash=Get-QAHash (Get-QAPath $game 'version.json')
    $records=@(foreach ($f in Get-ChildItem -LiteralPath (Get-QAPath $Root 'Diagnostics/Current') -Filter "Current-$label-*.json" -File) {
        $log=Get-Content -LiteralPath $f.FullName -Raw|ConvertFrom-Json
        if ($log.State -ceq 'Active' -and $log.Id -ceq $v.Id -and $log.Manifest -eq $versionHash) {$log}
    })
    if ($records.Count -ne 1 -or $records[0].Destination -ine $current) {throw 'No unique activation receipt'}
    $event=$records[0]
    foreach ($property in $event.Personal.PSObject.Properties) {
        $name=$property.Name
        if ($name -notmatch '^Windows/(FPSGAME|Engine)/Saved/') {throw 'Unexpected player path'}
        Assert-QAHash (Get-QAPath $current $name) $property.Value
    }
    Assert-QAInstalled $game $v
    if ($Group -eq 'Previous') {
        $folder=[IO.Path]::GetFullPath($event.Previous)
        $idMatch=[regex]::Match([IO.Path]::GetFileName($folder),'^Previous-(QA_[0-9]{6})-[a-f0-9]{32}$')
        if ([IO.Path]::GetDirectoryName($folder) -ine (Get-QAPath $Root '.work') -or !$idMatch.Success) {
            throw 'Unexpected rollback path'
        }
        $oldLabel=$idMatch.Groups[1].Value
        Assert-LocalTree $folder
        $oldVersion=Read-QAVersion (Get-QAPath $folder 'Windows/version.json') $publicKey
        if ($oldVersion.Label -cne $oldLabel -or $oldVersion.Number -ge $Number) {throw 'Invalid predecessor'}
        $stage=Get-Content -LiteralPath (Get-QAPath $ev 'stage-reuse.json') -Raw|ConvertFrom-Json
        if (!$stage.independent -or $stage.baseId -cne $oldVersion.Id) {throw 'Recovery source mismatch'}
        $expected=Get-ArchivedProof $oldLabel
    } else {
        $folder=[IO.Path]::GetFullPath("$PSScriptRoot/../../../Saved/StagedBuilds/Windows")
        Assert-LocalTree $folder
        $backup=Get-ArchivedProof $label
        $expected=@{}
        foreach ($row in $v.Files) {
            if ($row.Path -eq $qaMarker) {continue}
            $entry=$backup["Windows/$($row.Path)"]
            if (!$entry -or $row.Hash -ne $entry.Hash) {throw 'Stage and recovery hashes differ'}
            $expected[$row.Path]=$entry
        }
    }
    $tree=@(Get-ChildItem -LiteralPath $folder -Recurse -Force)
    $folders=@{}
    foreach ($rel in $expected.Keys) {
        $parent=[IO.Path]::GetDirectoryName($rel)
        while ($parent) {
            $folders[$parent.Replace('\','/')]=$true
            $parent=[IO.Path]::GetDirectoryName($parent)
        }
    }
    $files=@()
    foreach ($item in $tree) {
        $rel=$item.FullName.Substring($folder.Length+1).Replace('\','/')
        if ($item.LinkType -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $rel -match '(^|/)(Saved|SaveGames?|Profiles|UserData|Crashes|Logs)(/|$)|\.(sav|savbak|dmp)$') {
            throw "Linked file or personal data, retain entire folder: $rel"
        }
        if ($item.PSIsContainer) {
            if (!$folders.ContainsKey($rel)) {throw "Unknown directory: $rel"}
            continue
        }
        $record=$expected[$rel]
        if (!$record -or $record.Size -ne $item.Length) {throw "Unrecognized member: $rel"}
        if (@((Get-Item -LiteralPath $item.FullName -Stream *)|Where-Object Stream -ne ':$DATA').Count) {
            throw "Unexpected file stream: $rel"
        }
        $files+=[pscustomobject]@{Name=$rel;Bytes=$item.Length;Hash=$record.Hash;Backup=$record.File}
    }
    if (!$files.Count -or $expected.Count -ne $files.Count) {throw 'Incomplete roster'}
    foreach ($f in $files) {
        Assert-QAHash (Get-QAPath $folder $f.Name) $f.Hash
        Assert-QAHash $f.Backup $f.Hash
    }
    Assert-QAHash (Get-QAPath $game 'version.json') $versionHash
    if (@(Get-ChildItem -LiteralPath $folder -File -Recurse -Force).Count -ne $files.Count) {throw 'Concurrent change'}
    [pscustomobject]@{Current=$label;Manifest=$versionHash;Group=$Group;Folder=$folder;Files=$files;
        Count=$files.Count;Bytes=($files|Measure-Object Bytes -Sum).Sum;CheckedUtc=[datetime]::UtcNow.ToString('o')}
} finally {$publicKey.Dispose()}
