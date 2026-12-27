$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$root="$env:FPS_ART_PRODUCTION/PriestessGuardSet20261222/PlayerR1/Review/GuardStage"
& "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" "$PSScriptRoot/studio_host.py"
if($LASTEXITCODE){throw 'Studio setup failed'}
New-Item -ItemType Directory -Path "$root/Content" -Force | Out-Null
foreach($name in @('Characters','Weapons','UI','AsianMale_Jason','Player')){
    if((Test-Path "$p/Content/$name") -and !(Test-Path "$root/Content/$name")){New-Item -ItemType Junction -Path "$root/Content/$name" -Target "$p/Content/$name" | Out-Null}
}
$cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Build/BatchFiles/Build.bat'
& $cmd GuardStageEditor Win64 Development "-Project=$root/GuardStage.uproject" -WaitMutex -NoHotReload "-Log=$root/author.log"
exit $LASTEXITCODE
