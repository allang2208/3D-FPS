param(
    [string]$Python='python',
    [string]$ArtPython=$env:FPSGAME_ART_PYTHON,
    [string]$Blender=$env:BLENDER_EXE
)
$ErrorActionPreference='Stop'
if (-not $ArtPython) { $ArtPython=$Python }
if (-not $Blender) { $Blender='blender' }
$old=$env:FPSGAME_FONTTOOLS
try {
    $env:FPSGAME_FONTTOOLS=& $Python -I -B -c "from pathlib import Path; import fontTools; print(Path(fontTools.__file__).resolve().parents[1])"
    if($LASTEXITCODE -ne 0){throw 'fontTools is required.'}
    & $ArtPython -I -B (Join-Path $PSScriptRoot 'author_art.py')
    if($LASTEXITCODE -ne 0){throw 'Dealer artwork production failed.'}
} finally {
    $env:FPSGAME_FONTTOOLS=$old
}
& $Python -I -B (Join-Path $PSScriptRoot 'AudioV3/author_audio.py')
if($LASTEXITCODE -ne 0){throw 'Dealer laugh production failed.'}
& $Blender -b --factory-startup --disable-autoexec -t 3 --python-exit-code 1 --python (Join-Path $PSScriptRoot 'author_model.py')
if($LASTEXITCODE -ne 0){throw 'Dealer model production failed.'}
