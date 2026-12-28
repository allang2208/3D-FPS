# Reuse the previous full resolution R10 master photographs. Two new views use its saved model.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run='Studio',
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
      [ValidateSet('CPU','OPTIX')][string]$Device='OPTIX')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$base="$project/SourceAssets/Afternoon/Garments"
$env:DN_WORK="$base/R11"
$env:AF_DEVICE=$Device
$env:AF_RES='100'
$common=Join-Path (Split-Path $PSScriptRoot -Parent) 'Stride'
$root='F:/FPSGAMEData/ArtReviews/Afternoon'
$group="$root/20261227-Bias-R11/$Run"
$prior="$root/20261227-Stride-R10/Photographs/Studio/R10"
foreach($edition in 'R10','R11'){
    New-Item -ItemType Directory -Path "$group/$edition" -Force|Out-Null
}
Copy-Item -Path "$prior/*.png" -Destination "$group/R10"
function Write-AfternoonViews([string]$Edition,[int]$Samples,[string[]]$Views) {
    $env:AF_SAMPLES=[string]$Samples
    $dest="$group/$Edition"
    $pending=@($Views|Where-Object {-not (Test-Path -LiteralPath "$dest/$_.png")})
    if($pending.Count -eq 0){return}
    $log="$dest/"+$pending[0]+'.log'
    & $Blender -b --factory-startup -t 6 "$base/$Edition/Author/Afternoon_WhiteDragon.blend" --python-exit-code 1 --python "$common/photos.py" -- $dest @pending *> $log
    if($LASTEXITCODE){Get-Content $log -Tail 9;throw "Photograph $Edition"}
    Get-Content $log |Select-String 'Saved:'
}
Write-AfternoonViews 'R11' 28 @('silhouette','skirt','portrait','back','hip','fold','fall')
Write-AfternoonViews 'R11' 20 @('crouch','kneel','slide','rise','run','balance','lift')
Write-AfternoonViews 'R10' 20 @('balance','lift')
$doc=(Get-Content -LiteralPath "$common/photos.html" -Raw -Encoding UTF8).Replace('R10','R11').Replace('R9','R10').Replace('../../index.html','../index.html')
$doc=$doc.Replace('观察腰鳞、背带和挎包接触后摆的位置。','看蓝披肩两层的交界，以及后摆中央的褶皱。')
$doc=$doc.Replace("['slide','滑铲'",@"
['balance','击倒抬臂',1420,1290,'Knockdown · 第 18 帧。观察两臂同时抬起时的披肩开口。'],
  ['lift','肩部背面',1460,1070,'Knockdown · 第 18 帧。对比围巾、肩峰和披肩滚边。'],
  ['slide','滑铲'
"@)
$doc=$doc.Replace('show(0)','show(shots.findIndex(s=>s[0]==="fall"))')
Set-Content -LiteralPath "$group/index.html" -Value $doc -Encoding UTF8
