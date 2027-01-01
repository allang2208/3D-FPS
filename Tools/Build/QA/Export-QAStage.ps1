# Called inside the exclusive package ticket. The UAT staging directory is
# disposable and must never share writable files with any signed release.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Destination,
      [Parameter(Mandatory)][int]$ReuseFrom,
      [switch]$Independent)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
$stage=[IO.Path]::GetFullPath("$PSScriptRoot/../../../Saved/StagedBuilds/Windows")
$job=Get-Item -LiteralPath $Destination
if ($job.Parent.Name -ne '.work' -or $job.Name -notmatch '^QA_\d{6}-[a-f0-9]{32}$' -or
    !$env:FPSGAME_QUEUE_BATCH) { throw 'Expected a private queued QA package job.' }
$qaRoot=$job.Parent.Parent.FullName
$old=Get-QABuildRoot $qaRoot $ReuseFrom
$key=Get-QAPublicKey (Get-QAPath $qaRoot 'Publisher.xml')
try { $base=Read-QAVersion (Get-QAPath $old 'version.json') $key }
finally { $key.Dispose() }
if ($base.Number -ne $ReuseFrom) { throw 'Wrong previous QA version.' }
Assert-QAIdentity $old $base
Assert-QANoLink $stage
$target=Get-QAPath $Destination 'Windows'
if (Test-Path -LiteralPath $target) { throw 'Never overlay a stage.' }
$known=@{}
$useLinks=[IO.DriveInfo]::new($job.PSDrive.Name).DriveFormat -eq 'NTFS'
foreach ($entry in $base.Files) {
    if ($useLinks -and $entry.Path -match '^FPSGAME/Content/Paks/[^/]+\.(pak|ucas|utoc)$') {
        $known[$entry.Path]=$entry.Hash
    }
}
$rows=@(Get-QAInventory $stage)
$shared=@{}
[long]$bytes=0
[long]$reused=0
foreach ($entry in $rows) {
    if ($known[$entry.Path] -eq $entry.Hash) {
        $shared[$entry.Path]=$entry.Hash
        $reused += $entry.Size
    } else { $bytes += $entry.Size }
}
if ($Independent) {
    # This candidate becomes Current by same-volume rename. It must have no
    # outside hardlinks to the old installation when it is retired.
    Assert-QARotationRoom $qaRoot ($bytes+$reused+512MB) $base
} else { Assert-QARoom $Destination ($bytes+64MB) 4GB }
foreach ($entry in $rows) {
    if ($Independent) { Assert-QARoom $Destination ($entry.Size+128MB) 32GB }
    $dst=Get-QAPath $target $entry.Path
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    if ($shared.ContainsKey($entry.Path)) {
        $original=Get-QAPath $old $entry.Path
        if ($Independent) {
            [IO.File]::Copy($original,$dst,$false)
        } else {
            [void](New-Item -ItemType HardLink -Path $dst -Target $original -ErrorAction Stop)
        }
    } else {
        [IO.File]::Copy((Get-QAPath $stage $entry.Path),$dst,$false)
    }
}
# Build-QA rehashes every file against this inventory before signing the final manifest.
[ordered]@{base=$base.Label;baseId=$base.Id;sharedContainers=$(if ($Independent) {0} else {$shared.Count})
    sharedBytes=$(if ($Independent) {0} else {$reused});copiedBytes=$(if ($Independent) {$bytes+$reused} else {$bytes})
    independent=[bool]$Independent;reusedBytes=$reused;reusedContainers=$shared.Count;files=$rows} |
    ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$Destination/Evidence/stage-reuse.json" -Encoding UTF8
Write-Host "Fresh cook: $($shared.Count) identical containers, $reused bytes from baseline, $bytes from fresh stage. Independent=$Independent"
