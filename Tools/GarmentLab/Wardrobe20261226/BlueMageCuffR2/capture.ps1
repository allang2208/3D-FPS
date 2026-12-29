[CmdletBinding()]
param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take)
$ErrorActionPreference='Stop'
$root=(Get-Item "$PSScriptRoot/../../../..").FullName
$dir=New-Item -ItemType Directory -Path "$root/Work/BlueMageCuffR2/$Take" -ErrorAction Stop
# Reuse the R1 Final01 full camera and closeup. The opposite wrist camera
# is replayed on the same 60 Hz clip clock with the old Reverse02 settings.
$options=@('-run=BlueCuffReview',"-CuffDir=$Take",'-CuffR2','-ReverseWrist','-ImagesOnly',
    '-AllowCommandletRendering','-d3d12','-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoAutoSDK',
    '-NoTurnkey','-Multiprocess','-stdout','-FullStdOutLogOutput','-NoVSync',
    '-EV=0.25','-Reach=5','-Side=20','-Top=12','-Macro=51','-EyeX=-7','-EyeY=2','-EyeZ=7','-Pitch=-15','-Yaw=2','-Fov=96')
$options | ConvertTo-Json | Set-Content -LiteralPath "$($dir.FullName)/capture.json" -Encoding utf8
& "$root/Tools/Build/Invoke-UEHeavy.ps1" -CommandletArguments $options -OutputPath "$($dir.FullName)/render.log" -ReadOnlyReview -AssetMutex -AllEditors
exit $LASTEXITCODE
