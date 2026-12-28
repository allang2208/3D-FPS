# Encode only completed in-world frame sequences. Keep the unaltered PNG sources.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]{1,30}$')][string]$Take,
      [string]$FFmpeg='')
$ErrorActionPreference='Stop'
if(!$FFmpeg){$FFmpeg=(& py -3.11 -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())').Trim()}
$dir="F:/FPSGAMEData/ArtReviews/Afternoon/20261227-GodSpace/$Take"
if(!(Test-Path "$dir/plaza.png") -or @(Get-ChildItem "$dir/motion_*.png").Count -ne 120){throw 'Incomplete UE capture'}
$frames=@('-v','error','-nostdin','-framerate','24','-start_number','0','-i',"$dir/motion_%03d.png",'-an')
& $FFmpeg @frames -c:v libx264 -threads 4 -pix_fmt yuv420p -crf 15 -preset medium -movflags +faststart -n "$dir/Afternoon.mp4"
if($LASTEXITCODE){throw 'Video encoding failed'}
& $FFmpeg @frames -filter_complex "fps=12,scale=576:-1:flags=lanczos,split[g][p];[p]palettegen=max_colors=240:stats_mode=diff[palette];[g][palette]paletteuse=dither=bayer:bayer_scale=3" -loop 0 -n "$dir/Afternoon.gif"
if($LASTEXITCODE){throw 'GIF encoding failed'}
Copy-Item -LiteralPath "$PSScriptRoot/index.html" -Destination "$dir/index.html"
Get-Item "$dir/Afternoon.mp4","$dir/Afternoon.gif"|Select-Object Name,Length
