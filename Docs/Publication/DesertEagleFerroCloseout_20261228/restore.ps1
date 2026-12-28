[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$ArchiveRoot='Y:/备份/trash/DesertEagleFerroCloseout_20261228'
)
$ErrorActionPreference='Stop'
$manifest=Join-Path $ArchiveRoot 'retired.json'
$summary=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'retired-summary.json') -Raw -Encoding utf8 | ConvertFrom-Json
if((Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash -ne $summary.manifestSHA256){throw 'Manifest mismatch'}
$index=Get-Content -LiteralPath $manifest -Raw -Encoding utf8|ConvertFrom-Json
$matchesFound=@($index.records|Where-Object {$_.source -eq $Source -and $_.state -eq 'retired'})
if($matchesFound.Count -ne 1){throw 'Expected one exact original path'}
$entry=$matchesFound[0]
$relative=$entry.source.Substring(0,1)+'\'+$entry.source.Substring(3)
$inputFile=Join-Path $ArchiveRoot $relative
$folder=(Get-Item -LiteralPath $OutputDirectory)
if(!$folder.PSIsContainer -or $folder.LinkType){throw 'Use a dedicated recovery folder'}
$dest=Join-Path $folder.FullName ([IO.Path]::GetFileName($entry.source))
if(Test-Path -LiteralPath $dest){throw 'Destination exists'}
if((Get-FileHash -LiteralPath $inputFile -Algorithm SHA256).Hash -ne $entry.sha256){throw 'Archive hash mismatch'}
[IO.File]::Copy($inputFile,$dest,$false)
if((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash -ne $entry.sha256){throw 'Recovered file hash mismatch'}
Get-Item -LiteralPath $dest
