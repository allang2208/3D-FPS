# Create a fresh set of motion candidates, no publication into a game world.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Version='R1',
    [string]$MotionBricks='E:/Tools/motionbricks',
    [string]$FFmpeg='')
$ErrorActionPreference='Stop'
& "$PSScriptRoot/prepare.ps1" -Version $Version
$env:PYTHONUTF8='1';$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
$env:OMP_NUM_THREADS='3';$env:OPENBLAS_NUM_THREADS='2'
$env:MOTIONBRICKS_ROOT=$MotionBricks
$env:WARP_CACHE_DIR='E:/Tools/.warp_cache'
$py="$env:TIDE_PROJECT/../_tools/GarmentLab/env/drape/Scripts/python.exe"
if(!$FFmpeg){$FFmpeg=(& py -3.11 -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())").Trim()}
$env:TIDE_FFMPEG=$FFmpeg
foreach($step in 'direct','generate','perform','hero','side','reels','orbit_data','publish'){
    $binary=if($step -eq 'generate'){"$MotionBricks/.venv/Scripts/python.exe"}else{$py}
    $parameters=if($step -in 'hero','side'){@("$PSScriptRoot/studio.py",$step)}else{@("$PSScriptRoot/$step.py")}
    & $binary @parameters *> "$env:TIDE_SRC/Logs/$step.log"
    if($LASTEXITCODE){Get-Content "$env:TIDE_SRC/Logs/$step.log" -Tail 9;throw "Stopped at $step"}
}
Write-Output "$env:TIDE_REVIEW/Tide_preview.html"
