# Pair same-pose images. Only render if explicitly requested, into a new directory.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run='20261227-Wisp-R14',
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
      [switch]$Render)
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$base="$project/SourceAssets/Afternoon/Heads"
$env:AF_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/$Run"
$env:AF_DEVICE='CPU'
$rig=Join-Path (Split-Path $PSScriptRoot -Parent) 'Lantern'
if($Render){
    if(Test-Path -LiteralPath $env:AF_REVIEW){throw 'Specify a new run for a fresh set of images'}
    New-Item -ItemType Directory -Path "$env:AF_REVIEW/Design"|Out-Null
    foreach($name in 'Afternoon','Afternoon_Profile'){
        Copy-Item -LiteralPath "$base/R1/$name.png" -Destination "$env:AF_REVIEW/Design"
    }
    foreach($edition in 'R13','R14'){
        $dest="$env:AF_REVIEW/$edition"
        New-Item -ItemType Directory -Path $dest|Out-Null
        & $Blender -b --factory-startup -t 6 "$base/$edition/Author/Afternoon_Sky.blend" --python-exit-code 1 --python "$rig/studio_views.py" -- $edition 1152 16 profile side calm nap paper guards farbank oblique portrait travel joy rain aurora storm *> "$dest/studio.log"
        if($LASTEXITCODE){throw "Render $edition"}
    }
}
$html=(Get-Content "$rig/compare.html" -Raw -Encoding UTF8).Replace('R13','R14').Replace('R12','R13')
$html=$html.Replace("['oblique','斜侧'",@"
['farbank','对侧','看纸船另一侧的船舷和船后海景。'],
 ['nap','帽口短绒','滚边和线迹之间的短纤维根部跟随衣片变形。'],
 ['paper','折纸船','观察船底接触阴影和折痕，留意白色船舷与后方海浪的层次。'],
 ['guards','系带护片','比较靴面两侧皮革宽度与缝线位置。'],
 ['oblique','斜侧'
"@)
$html=$html.Replace("let i=0,mode='ref'","let i=2,mode='pair'").Replace('观察玻璃外凸、铜框厚度及帽檐遮挡。','90° 侧面。看纸船轮廓、镜片内缘和船后海景。')
Set-Content -LiteralPath "$env:AF_REVIEW/index.html" -Value $html -Encoding UTF8
