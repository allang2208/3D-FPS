$ErrorActionPreference = 'Stop'
$ue = Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'"
if ($ue) { Write-Error "UnrealEditor.exe is running (PID=$($ue.ProcessId)); close UE before authoring."; exit 2 }
$logDir = "F:\FPSGAMEData\ArtProduction\MeteorCataclysmR8_20261128\R8"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
& "E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "D:\FPS3D\FPSGAME\FPSGAME.uproject" `
    -run=pythonscript -script="D:\FPS3D\FPSGAME\Tools\Skills\author_meteor_cataclysm_r8.py" `
    -NullRHI -unattended -nop4 -nosplash -nosound -NoLiveCoding -multiprocess -NoAssetRegistryCacheWrite -AssetGatherAll=false `
    -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache -ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen `
    "-abslog=$logDir\author_r8.log"
exit $LASTEXITCODE
