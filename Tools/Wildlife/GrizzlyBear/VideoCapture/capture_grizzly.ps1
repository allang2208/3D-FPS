# Grizzly R4 offline capture. No UE operations here. Always allocate a new scratch workspace.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$McaHome,
    [Parameter(Mandatory)][string]$Blender,
    [Parameter(Mandatory)][string]$Ffmpeg,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$SourceR1,
    [Parameter(Mandatory)][string]$SourceR2,
    [Parameter(Mandatory)][string]$SourceR3,
    [Parameter(Mandatory)][string]$Videos,
    [Parameter(Mandatory)][string]$Stage,
    [Parameter(Mandatory)][string]$Output
)
$ErrorActionPreference='Stop'
$original=Join-Path $McaHome 'ComfyUI\custom_nodes\ComfyUI-MoCapAnything-V2'
$mcaPy=Join-Path $McaHome '.venv\Scripts\python.exe'
$repo=Join-Path $Stage 'mca'
$files=[ordered]@{
    Fall='Grizzly_bear_falls_and_stands_665c9eba_1080p.mp4'
    Stun='Grizzly_bear_swaying_in_studio_664d75ad_1080p.mp4'
    Hit='Grizzly_bear_reacting_to_impacts_89ea1fc8_1080p.mp4'
    Death='Grizzly_bear_collapsing_in_studio_7a8ffe5a_1080p.mp4'
}
if((Test-Path -LiteralPath $Stage) -or (Test-Path -LiteralPath $Output)){throw 'Choose new, unused stage and output paths.'}
if($Stage -match '[^\x00-\x7F]'){throw 'MCA/OpenCV needs an ASCII scratch path.'}
foreach ($f in $files.Values) { Get-Item -LiteralPath (Join-Path $Videos $f) | Out-Null }
New-Item -ItemType Directory -Path $Stage,$Output | Out-Null
foreach ($sub in 'tmp','inputs','mca','logs','raw'){New-Item -ItemType Directory -Path (Join-Path $Stage $sub) | Out-Null}
foreach ($sub in 'Master','Rig','Exports','Original','Capture','Raw'){New-Item -ItemType Directory -Path (Join-Path $Output $sub) | Out-Null}
foreach ($f in 'win','preprocess','inference','models','utils','data','datasets','vendor','wincompat.py','LICENSE','LICENSE_NOTICE.txt'){
    Copy-Item -LiteralPath (Join-Path $original $f) -Destination $repo -Recurse
}
# R3's bear points down Blender -Y with Z up, but its head is nearly level with
# its hips. The add-on's humanoid head-minus-root up-axis heuristic is invalid.
$fix="$repo\win\blender_make_wiggle.py"
$txt=Get-Content -LiteralPath $fix -Raw
$txt.Replace('k = max(range(3), key=lambda i: abs(v[i]))','k = 2').Replace('up[k] = 1.0 if v[k] > 0 else -1.0','up[k] = 1.0') | Set-Content -LiteralPath $fix -Encoding utf8
$common="$repo\utils\common.py"
(Get-Content -LiteralPath $common -Raw).Replace('batch_size = 512','batch_size = 12') | Set-Content -LiteralPath $common -Encoding utf8
$env:MCA_MODELS_DIR=Join-Path $McaHome 'ComfyUI\models\mocapanything'
$env:MCA_WORKSPACE="$Stage\character"
$env:BLENDER_BIN=$Blender
$env:PYTHONNOUSERSITE='1'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:MCA_MATTING='birefnet'
$env:HF_HOME="$env:MCA_MODELS_DIR\hf"
$env:HF_HUB_CACHE="$env:HF_HOME\hub"
$env:HF_HUB_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:HF_HUB_DISABLE_PROGRESS_BARS='1'
$env:HF_MODULES_CACHE="$Stage\hf_modules"
$env:MPLCONFIGDIR="$Stage\mpl"
$env:TORCH_HOME="$Stage\torch"
$env:MCA_WORKERS='1'
$env:PYTORCH_ALLOC_CONF='max_split_size_mb:192'
$env:OMP_NUM_THREADS='4'
$env:OPENBLAS_NUM_THREADS='4'
$env:TEMP="$Stage\tmp"
$env:TMP=$env:TEMP
$tools=Split-Path $PSScriptRoot -Parent
& $Blender -b --factory-startup --disable-autoexec "$SourceR3\Master\SK_GrizzlyBear_R3.blend" -t 5 --python-exit-code 1 --python "$PSScriptRoot\reference.py" -- "$Stage\inputs"
if($LASTEXITCODE){throw 'Reference export failed'}
# Supply explicit texture files for the .fbm sidecars when the Blender images have no file extension.
New-Item -ItemType Directory -Path "$Stage\inputs\Grizzly.fbm" -Force | Out-Null
Copy-Item -LiteralPath "$SourceR2\Textures\T_GrizzlyBear_BC.png" -Destination "$Stage\inputs\Grizzly.fbm\Image_0"
Copy-Item -LiteralPath "$SourceR2\Textures\T_GrizzlyBear_N.png" -Destination "$Stage\inputs\Grizzly.fbm\Image_2"
Push-Location -LiteralPath $repo
try {
    & $mcaPy -u win\mocap_cli.py prepare --name Grizzly --base "$Stage\inputs\Grizzly.fbx" --blender $Blender --front '+z' *> "$Stage\logs\prepare.log"
    if($LASTEXITCODE){throw 'Grizzly reference preparation failed'}
} finally {Pop-Location}
$mtl="$Stage\character\zoo\characters_face_zplus\Grizzly\base_mesh.mtl"
$maps=$SourceR2.Replace('\','/')+'/Textures'
(Get-Content -LiteralPath $mtl -Raw) -replace '(?m)^map_Kd .*$',"map_Kd $maps/T_GrizzlyBear_BC.png" -replace '(?m)^map_Bump .*$',"map_Bump -bm 1.000000 $maps/T_GrizzlyBear_N.png" | Set-Content -LiteralPath $mtl -Encoding utf8
foreach($k in $files.Keys){
    $src=Join-Path $Videos $files[$k]
    Copy-Item -LiteralPath $src -Destination "$Output\Original"
    & $Ffmpeg -v error -nostdin -threads 4 -i $src -an -vf 'scale=960:540:flags=lanczos' -c:v libx264 -crf 13 -threads 5 -pix_fmt yuv420p "$Stage\inputs\$k.mp4"
    if($LASTEXITCODE){throw "Video conversion failed for $k"}
}
& $mcaPy -u "$PSScriptRoot\capture.py" $repo $Stage Fall Stun Hit Death *> "$Stage\logs\capture.log"
if($LASTEXITCODE){throw 'MoCapAnything inference failed'}
foreach($k in $files.Keys){
    foreach($suffix in '.json','.bvh','_pose_pred.npy','_rot6d_pred.npy'){
        Copy-Item -LiteralPath "$Stage\raw\$k$suffix" -Destination "$Output\Raw"
    }
    $result=Get-Content "$Stage\raw\$k.json" -Raw | ConvertFrom-Json
    $model=Get-ChildItem -LiteralPath $result.work_dir -Recurse -Filter 'Grizzly_mesh.glb' | Select-Object -First 1
    Copy-Item -LiteralPath $model.FullName -Destination "$Output\Raw\$k.glb"
}
Copy-Item -LiteralPath "$Stage\logs\capture.log","$Stage\logs\prepare.log","$Stage\inputs\Grizzly.fbx","$Stage\character\zoo\ref_images\Grizzly.jpg","$repo\LICENSE","$repo\LICENSE_NOTICE.txt" -Destination "$Output\Capture"
& $Python "$PSScriptRoot\fit_takes.py" $SourceR1 $SourceR3 $Stage "$Stage\fit"
if($LASTEXITCODE){throw 'Motion fit failed'}
& $Python "$PSScriptRoot\package.py" $SourceR3 $Stage $Output
if($LASTEXITCODE){throw 'Motion packaging failed'}
& $Blender -b --factory-startup --disable-autoexec "$SourceR3\Master\SK_GrizzlyBear_R3.blend" -t 6 --python-exit-code 1 --python "$tools\author_bear.py" -- $Output --reactions
if($LASTEXITCODE){throw 'FBX baking failed'}
& $Blender -b --factory-startup --disable-autoexec "$Output\Master\SK_GrizzlyBear_R4.blend" -t 6 --python-exit-code 1 --python "$tools\export_glb.py" -- $Output
if($LASTEXITCODE){throw 'GLB export failed'}
