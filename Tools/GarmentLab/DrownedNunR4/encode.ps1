param([Parameter(Mandatory)][string]$Folder,[string]$Root='D:/FPS3D/_tools/GarmentLab',[string]$Encoder)
$ErrorActionPreference='Stop'
if(!$Encoder){
    $basePython=((Get-Content -LiteralPath "$Root/env/drape/pyvenv.cfg")|Where-Object {$_ -like 'home = *'}|Select-Object -First 1) -replace '^home = ',''
    $Encoder=& (Join-Path $basePython 'python.exe') -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'
}
& $Encoder -hide_banner -loglevel error -n -framerate 24 -i "$Folder/Review/Turn/%04d.png" -an -c:v libx264 -crf 16 -threads 4 -pix_fmt yuv420p -movflags '+faststart' "$Folder/Review/DrownedNun_R4_360.mp4"
if($LASTEXITCODE){throw 'Movie encode'}
