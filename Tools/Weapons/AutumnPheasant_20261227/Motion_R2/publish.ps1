$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$w=Join-Path $root 'Work/AutumnPheasant_20261227/Motion_R2'
$prod='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Motion_R2'
$rev='F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R2'
$rows=Get-Content -LiteralPath "$w/release.json" -Raw | ConvertFrom-Json
$plan=@()
foreach($r in $rows) {
    if ($r.path -notmatch '^(Master/[a-zA-Z_0-9]+\.(blend|json|wav)|Review/[a-zA-Z_0-9]+\.(png|mp4|html)|AutumnPheasant_Motion_R2\.zip)$'){throw $r.path}
    $to=if($r.path.StartsWith('Review/')){Join-Path $rev $r.path.Substring(7)}elseif($r.path.StartsWith('Master/')){Join-Path $prod $r.path.Substring(7)}else{Join-Path $prod $r.path}
    $from=Join-Path $w $r.path
    if (Test-Path -LiteralPath $to){throw "Existing file $to"}
    if ((Get-FileHash -LiteralPath $from).Hash -ne $r.sha256){throw $from}
    $plan+=[pscustomobject]@{From=$from;To=$to;SHA=$r.sha256}
}
foreach ($p in $plan) {
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($p.To)) | Out-Null
    [IO.File]::Copy($p.From,$p.To,$false)
    if ((Get-FileHash -LiteralPath $p.To).Hash -ne $p.SHA){throw $p.To}
}
[IO.File]::Copy("$w/release.json","$prod/release.json",$false)
Write-Output "Copied and compared $($plan.Count) files, plus release.json"
