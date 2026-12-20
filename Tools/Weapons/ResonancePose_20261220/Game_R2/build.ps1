$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path
if($root -ne 'D:\FPS3D\FPSGAME'){throw 'Expected FPSGAME root'}
$project="$root\FPSGAME.uproject"
$work="$root/Work/ResonancePose_20261220/Game_R2"
# The editor may have a same-named isolated project in F:. Compare the complete project argument.
while($true){
    $busy=Get-CimInstance Win32_Process -Filter "Name LIKE 'UnrealEditor%'"|Where-Object {$_.CommandLine -match 'D:[/\\]FPS3D[/\\]FPSGAME[/\\]FPSGAME\.uproject' -or [string]::IsNullOrWhiteSpace($_.CommandLine)}
    if(!$busy){break}
    if($busy|Where-Object {$_.Name -eq 'UnrealEditor.exe'}){throw 'FPSGAME live editor in use'}
    Start-Sleep -Seconds 5
}
$log="$root/Saved/BuildEditor/build-$(Get-Date -Format yyyyMMdd-HHmmss).log"
& 'E:/Program Files (x86)/UE_5.8/Engine/Build/BatchFiles/Build.bat' FPSGAMEEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReload -NoHotReloadFromIDE -NoUBTMakefiles "-Log=$log" *> "$work/build.log"
if($LASTEXITCODE){throw "Build failed with $LASTEXITCODE. See $log"}
Write-Output "FPSGAMEEditor built. $log"
