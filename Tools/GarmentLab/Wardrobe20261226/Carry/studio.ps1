$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../../..").Path
$root="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry/GuardStage"
& "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" "$PSScriptRoot/studio.py"
if($LASTEXITCODE){throw 'Studio setup failed'}
New-Item -ItemType Directory -Path "$root/Content" -Force | Out-Null
$cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Build/BatchFiles/Build.bat'
& $cmd GuardStageEditor Win64 Development "-Project=$root/GuardStage.uproject" -WaitMutex -NoHotReload -NoHotReloadFromIDE "-Log=$root/author.log"
exit $LASTEXITCODE
