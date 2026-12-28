# Offline rest-pose and motion audit only when requested by the user.
param([string]$Edition='R4',[Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$env:GARMENTLAB=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab'
$env:AF_BASE=Join-Path $project 'SourceAssets/Afternoon'
$env:DN_WORK=Join-Path $env:AF_BASE "Garments/$Edition"
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:AF_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/$Run"
if(Test-Path -LiteralPath $env:AF_REVIEW){throw 'Choose a new review directory'}
New-Item -ItemType Directory -Path $env:AF_REVIEW | Out-Null
foreach ($which in 'Before','Finish') {
    foreach($kind in 'pairs','skin'){
        & $Blender --background --factory-startup -t 4 --python-exit-code 1 --python "$PSScriptRoot/overlap.py" -- $which motion $kind
        if ($LASTEXITCODE){throw "$which $kind"}
    }
    $views=@('front','face','waist','side','back')
    $file="$env:AF_BASE/Heads/R2/Author/Afternoon_BothForms.blend"
    if ($which -eq 'Finish') {
        $file="$env:DN_WORK/Author/Afternoon_BothForms.blend"
        $views+=@('three','poseRunStart0','poseRunStart25','poseFallLoop6','poseLand9','poseDual.Idle0','poseDual.Whirlwind.Start31')
    }
    & $Blender --background --factory-startup -t 5 $file --python-exit-code 1 --python "$PSScriptRoot/review.py" -- $which @views
    if ($LASTEXITCODE){throw "$which render"}
}
& "$env:GARMENTLAB/env/drape/Scripts/python.exe" "$PSScriptRoot/receipt.py"
if ($LASTEXITCODE){throw 'Fit summary failed'}
