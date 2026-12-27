# Restore exactly one retired file. Existing files are always protected.
param([Parameter(Mandatory)][string]$Path)
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$storage=Split-Path -Parent (Get-Item "$root/Content").Target
. "$storage/ArtProduction/Apartment/Retention_20261227_R26/scope.ps1"
$items=Get-Content -LiteralPath "$prod\ApartmentR27_20261227\Retention\files.json" -Raw | ConvertFrom-Json
$file=[IO.Path]::GetFullPath($Path)
$row=@($items|Where-Object {$_.path -ieq $file})
if($row.Count -ne 1 -or (Test-Path -LiteralPath $file)){throw 'Path must be a single missing retired file'}
if(!($file.StartsWith("$review\ApartmentR27_20261227\") -or $file.StartsWith("$review\ApartmentR25_20261226\pass06\") -or $file -ieq $map25 -or $file.StartsWith("$prod\ApartmentR27_20261227\Host\Content\Props\ApartmentR27\"))){throw 'Not a retired apartment file'}
Assert-ApartmentPath ([IO.Path]::GetDirectoryName($file))
$rec=$row[0]
$zip=[IO.Compression.ZipFile]::OpenRead($rec.archive)
try {
    $tmp=$file+'.partial-'+[Guid]::NewGuid().ToString('N')
    [IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry($rec.blob),$tmp,$false)
    if((Get-ApartmentDigest $tmp) -ne $rec.sha256){throw 'SHA-256 mismatch'}
    [IO.File]::Move($tmp,$file,$false)
} finally {$zip.Dispose()}
Write-Output $file
