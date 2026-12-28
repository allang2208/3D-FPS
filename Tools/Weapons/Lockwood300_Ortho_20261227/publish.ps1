# Publish only the named reference sheets, flat vectors and source receipt. Do not replace existing editions.
param([string] $DataRoot='F:/FPSGAMEData')
$ErrorActionPreference = 'Stop'
$batch = Split-Path -Leaf $PSScriptRoot
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$stage = Join-Path $project "Work/$batch/R1"
$art = Join-Path $DataRoot "ArtProduction/SourceAssets/Weapons/$batch/R1"
$review = Join-Path $DataRoot "ArtReviews/Weapons/$batch/R1"
$files = [ordered]@{}
foreach ($name in 'LW300_R1.dxf','LW300_all.svg','LW300_side.svg','LW300_front.svg','LW300_top.svg','LW300_Reference_R1.zip') {
    $files["CAD/$name"] = Join-Path $art $name
}
$files['assembly.json'] = Join-Path $art 'assembly.json'
foreach ($name in 'LW300_Ortho_R1.png','LW300_Finish_R1.png','LW300_Preview_R1.png') {
    $files["Review/$name"] = Join-Path $review $name
}
foreach ($name in 'side.png','front.png','top.png') {
    $files["Views/$name"] = Join-Path $review "Views/$name"
}
foreach ($target in $files.Values) {
    if (Test-Path -LiteralPath $target) { throw "Existing edition at $target" }
}
foreach ($root in $art,$review,(Join-Path $review 'Views')) {
    [System.IO.Directory]::CreateDirectory($root) | Out-Null
}
foreach ($pair in $files.GetEnumerator()) {
    [System.IO.File]::Copy((Join-Path $stage $pair.Key), $pair.Value, $false)
    Write-Output $pair.Value
}
