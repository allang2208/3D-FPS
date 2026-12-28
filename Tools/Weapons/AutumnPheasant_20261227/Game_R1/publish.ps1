# Publish immutable R1 inputs, including the exact imported bone order and motion samples.
$ErrorActionPreference='Stop'
$p=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$w=Join-Path $p 'Work/AutumnPheasant_20261227/Game_R1'
$art=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$dest=Join-Path $art 'AutumnPheasant_20261227/Game_R1'
function Publish-Autumn725File([string]$InputFile,[string]$RelativeKey){
    $to=Join-Path $dest $RelativeKey
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))
    if(Test-Path -LiteralPath $to){
        if((Get-FileHash -LiteralPath $InputFile).Hash -ne (Get-FileHash -LiteralPath $to).Hash){
            throw "Existing release differs at $RelativeKey. Use a new version."
        }
    }else{[IO.File]::Copy($InputFile,$to,$false)}
}
foreach($dir in 'Source','Tracks'){
    $from=Join-Path $w $dir
    foreach ($f in Get-ChildItem -LiteralPath $from -File -Recurse) {
        if($f.Extension -notin '.wav','.png','.blend','.json','.npz','.fbx'){continue}
        Publish-Autumn725File $f.FullName ([IO.Path]::GetRelativePath($w,$f.FullName))
    }
}
foreach($file in 'poses.npz','Study/joints.json'){
    Publish-Autumn725File (Join-Path $w "../R6/$file") "MotionInput/$file"
}
foreach($file in 'mesh_saved.json','icon_master.png'){
    Publish-Autumn725File (Join-Path $w $file) $file
}
Write-Output "Published $dest"
