# Only when a fresh comparison of the two saved models is requested.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run,
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$base="$project/SourceAssets/Afternoon/Heads"
$env:AF_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/$Run"
$env:AF_DEVICE='CPU'
if(Test-Path -LiteralPath $env:AF_REVIEW){throw 'Choose a fresh review directory'}
New-Item -ItemType Directory -Path "$env:AF_REVIEW/Design"|Out-Null
foreach($name in 'Afternoon','Afternoon_Profile'){
    Copy-Item -LiteralPath "$base/R1/$name.png" -Destination "$env:AF_REVIEW/Design"
}
foreach($edition in 'R12','R13'){
    $dest="$env:AF_REVIEW/$edition"
    New-Item -ItemType Directory -Path $dest|Out-Null
    & $Blender -b --factory-startup -t 6 "$base/$edition/Author/Afternoon_Sky.blend" --python-exit-code 1 --python "$PSScriptRoot/studio_views.py" -- $edition 1152 16 calm profile side oblique portrait travel joy rain aurora storm *> "$dest/studio.log"
    if($LASTEXITCODE){throw "Render $edition"}
}
Copy-Item -LiteralPath "$PSScriptRoot/compare.html" -Destination "$env:AF_REVIEW/index.html"
