param([Parameter(Mandatory)][string]$Batch)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work=Join-Path $root 'Work/ASH12DirectFit_20261219'
$Batch=(Resolve-Path -LiteralPath $Batch).Path
if($Batch -ne 'F:\FPSGAMEData\ArtProduction\ASH12DirectFit_20261219\Game_R3'){throw 'Unexpected batch'}
$log=Get-Content "$work/build.log" -Tail 1
if($log -notmatch '^Editor modules built\..*Log: (.+)$'){throw 'Build unavailable'}
$build=$Matches[1]
$p=Get-Content "$Batch/Before/Under/published.json" -Raw|ConvertFrom-Json
if($p.target -ne 'F:\FPSGAMEData\Content\Weapons\TacticalDevices20260913\DirectFit20261219\ASH12'){throw 'Unexpected target'}
$items=Get-Content "$Batch/one_receipt.json" -Raw|ConvertFrom-Json
$all=Get-Content "$Batch/Before/Under/all_receipt.json" -Raw|ConvertFrom-Json
$layout=Get-Content "$Batch/Before/Under/placements.json" -Raw|ConvertFrom-Json
foreach($k in $layout.PSObject.Properties){
    $k.Value|Add-Member -NotePropertyName baked_ue_pitch -NotePropertyValue 0
}
$jobs=@()
foreach($tag in 'RL','BL','FL'){
    $k="ASH12_2_2_$tag"
    $q=$items.$k
    if(!$q -or $q.lods -ne 4 -or $q.path -ne "/Game/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/SM_Direct_$k"){throw "Bad item: $k"}
    $owner=$p.files|Where-Object {$_.package -ceq $q.path}
    $name="SM_Direct_$k.uasset"
    $dest=Join-Path $p.target $name
    if((Get-FileHash -LiteralPath $dest).Hash -ne $owner.sha256){throw "Another change detected $name"}
    $updated="$Batch/Stage/Content/Weapons/TacticalDevices20260913/DirectFit20261219/ASH12/$name"
    $latest="$Batch/Release/$name.ready"
    Copy-Item -LiteralPath $updated -Destination $latest
    $owner.sha256=(Get-FileHash -LiteralPath $latest).Hash
    $owner.length=(Get-Item -LiteralPath $latest).Length
    $layout.$k.baked_ue_pitch=-90
    $layout.$k.angle=0
    $all.$k=$q
    $jobs+=@{name=$name;src=$latest;dst=$dest}
}
if((Get-CimInstance Win32_Process -Filter "Name LIKE 'UnrealEditor%'"|Where-Object {$_.CommandLine -match 'FPSGAME\.uproject'})){throw 'Editor in use'}
foreach($j in $jobs){[IO.File]::Replace($j.src,$j.dst,"$Batch/Before/Under/$($j.name).previous")}
$layout|ConvertTo-Json -Depth 18|Set-Content "$Batch/placements.json" -Encoding utf8NoBOM
$all|ConvertTo-Json -Depth 15|Set-Content "$Batch/all_receipt.json" -Encoding utf8NoBOM
$p.build=$build
$p.published=(Get-Date -Format o)
$p|ConvertTo-Json -Depth 7|Set-Content "$Batch/published.json" -Encoding utf8NoBOM
Copy-Item -LiteralPath "$work/build.log",$build -Destination "$Batch/Release/"
Write-Output "Roseline bottom assembly published."
