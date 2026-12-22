param([string]$Root='D:/FPS3D/_tools/GarmentLab',[string]$Python="$env:LOCALAPPDATA/Programs/Python/Python311/python.exe")
$ErrorActionPreference='Stop'
$folder="$Root/env/patterns"
$env:TEMP=$env:TMP="$Root/tmp"
$env:PIP_CACHE_DIR="$Root/pip-cache"
$env:PIP_DISABLE_PIP_VERSION_CHECK='1'
$env:PYTHONNOUSERSITE='1'
if(!(Test-Path "$folder/Scripts/python.exe")){& $Python -m venv $folder;if($LASTEXITCODE){throw 'venv'}}
$exe="$folder/Scripts/python.exe"
$lock="$PSScriptRoot/patterns-win64.txt"
& $exe -m pip install -r $lock
if($LASTEXITCODE){throw 'pattern dependencies'}
& $exe -m pip freeze|Set-Content "$Root/env/patterns.freeze.txt" -Encoding utf8
