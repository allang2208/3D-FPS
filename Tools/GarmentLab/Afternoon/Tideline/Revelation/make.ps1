# Rebuild the offline R3 take from the approved R2 tracks. Publication is separate.
param([string]$FFmpeg='')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../../..").Path
$env:AF_BASE="$root/SourceAssets/Afternoon"
$env:TIDE_SRC="$env:AF_BASE/Tideline/R1"
$env:STAR="$env:AF_BASE/Tideline/R2"
$env:AF_DAY="$env:AF_BASE/Heads/R14"
$env:AF_HEADS="$env:AF_BASE/Heads/R2"
$env:DN_WORK="$env:AF_BASE/Garments/R15"
$env:AF_SIX="$env:AF_BASE/Garments/R6"
$env:DRAGON="$env:AF_BASE/Garments/R11"
$env:TIDE3="$env:AF_BASE/Tideline/R3"
$env:TIDE_REVIEW='F:/FPSGAMEData/ArtReviews/Afternoon/20261228-Tideline-R3'
$env:PYTHONUTF8='1';$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
$env:OMP_NUM_THREADS='3';$env:OPENBLAS_NUM_THREADS='2'
$py="$root/../_tools/GarmentLab/env/drape/Scripts/python.exe"
if(!$FFmpeg){$FFmpeg=(& py -3.11 -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())").Trim()}
$env:TIDE_FFMPEG=$FFmpeg
foreach($step in 'tailor','stream','stage'){
    $extra=if($step -eq 'stage'){@('hero','detail','sides')}else{@()}
    & $py "$PSScriptRoot/$step.py" @extra *> "$env:TIDE3/Logs/$step.log"
    if($LASTEXITCODE){Get-Content "$env:TIDE3/Logs/$step.log" -Tail 12;throw "Stopped at $step"}
}
Copy-Item -LiteralPath "$PSScriptRoot/Tideline.html" -Destination $env:TIDE_REVIEW -Force
Write-Output "$env:TIDE_REVIEW/Tideline.html"
