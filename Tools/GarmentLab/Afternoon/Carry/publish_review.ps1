param([Parameter(Mandatory)][ValidatePattern('^Carry[0-9A-Za-z_-]+$')][string]$Take)
$ErrorActionPreference='Stop'
$clips="F:/FPSGAMEData/ArtReviews/Afternoon/20261227-GodSpace"
$before="$clips/Plaza02"
$out="$clips/$Take"
$hub=Join-Path (Split-Path $PSScriptRoot -Parent) 'Hub'
$enc=(& py -3.11 -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())').Trim()
& py -3.11 "$PSScriptRoot/record.py" $out
if($LASTEXITCODE){throw 'Incomplete metrics'}
if(!(Test-Path -LiteralPath "$out/Afternoon.mp4")){& "$hub/motion.ps1" -Take $Take -FFmpeg $enc}
if(!(Test-Path -LiteralPath "$out/Compare.mp4")){
    & $enc -v error -nostdin -framerate 24 -i "$before/motion_%03d.png" -framerate 24 -i "$out/motion_%03d.png" -filter_complex 'hstack=inputs=2:shortest=1' -an -c:v libx264 -threads 4 -pix_fmt yuv420p -crf 16 -preset medium -movflags +faststart -n "$out/Compare.mp4"
    if($LASTEXITCODE){throw 'Comparison encode failed'}
}
Copy-Item -LiteralPath "$PSScriptRoot/compare.html" -Destination "$out/index.html" -Force
Write-Output "$out/index.html"
