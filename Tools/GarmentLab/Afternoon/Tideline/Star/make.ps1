# Rebuild in a fresh source and review directory. Existing R1 and R2 are preserved.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Version,
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
      [string]$FFmpeg='')
$ErrorActionPreference='Stop'
& "$PSScriptRoot/prepare.ps1" -Version $Version
$env:OLD_REVIEW='F:/FPSGAMEData/ArtReviews/Afternoon/20261227-Tideline-R1'
$env:PYTHONUTF8='1';$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
$env:OMP_NUM_THREADS='3';$env:OPENBLAS_NUM_THREADS='2'
$py="$env:TIDE_PROJECT/../_tools/GarmentLab/env/drape/Scripts/python.exe"
if(!$FFmpeg){$FFmpeg=(& py -3.11 -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())").Trim()}
$env:TIDE_FFMPEG=$FFmpeg
foreach($step in 'polish','native','blend','exchange','shoot','page'){
    if($step -eq 'blend'){
        & $Blender --background --factory-startup -t 5 "$env:DN_WORK/Author/Afternoon_Carry.blend" --python-exit-code 1 --python "$PSScriptRoot/blend.py" *> "$env:STAR/Logs/$step.log"
    }elseif($step -eq 'exchange'){
        & $Blender --background --factory-startup -t 5 "$env:STAR/Masters/Afternoon_Star.blend" --python-exit-code 1 --python "$PSScriptRoot/exchange.py" *> "$env:STAR/Logs/$step.log"
    }else{
        & $py "$PSScriptRoot/$step.py" *> "$env:STAR/Logs/$step.log"
    }
    if($LASTEXITCODE){Get-Content "$env:STAR/Logs/$step.log" -Tail 12; throw "Stopped at $step"}
}
Write-Output "$env:TIDE_REVIEW/Star.html"
