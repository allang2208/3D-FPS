[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take,
    [ValidateSet("Scout","Full","PerfOnly","ImagesOnly")][string]$Mode="Full",
    [ValidateSet("Both","ReloadOnly","SwingOnly")][string]$Action="Both",
    [float]$Exposure=.35,[float]$Reach=10,[float]$Top=12,[float]$Side=16,[float]$Macro=39,
    [float]$EyeX=0,[float]$EyeY=-7,[float]$EyeZ=7,[float]$Pitch=0,[float]$Yaw=0,[float]$Fov=98,
    [switch]$HideWeapon,[switch]$Recreate
)
$ErrorActionPreference='Stop'
$project=(Get-Item "$PSScriptRoot/../../../..").FullName
$dir=New-Item -ItemType Directory -Path "$project/Work/BlueMageCuffR1/$Take" -ErrorAction Stop
$options=@('-run=BlueCuffReview', "-CuffDir=$Take",'-AllowCommandletRendering','-d3d12','-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoAutoSDK','-NoTurnkey','-Multiprocess','-stdout','-FullStdOutLogOutput','-NoVSync',
    "-EV=$Exposure","-Reach=$Reach","-Side=$Side","-Top=$Top","-Macro=$Macro","-EyeX=$EyeX","-EyeY=$EyeY","-EyeZ=$EyeZ","-Pitch=$Pitch","-Yaw=$Yaw","-Fov=$Fov")
if($Mode -ne 'Full'){$options+="-"+$Mode}
if($Action -ne 'Both'){$options+="-"+$Action}
if($HideWeapon){$options+='-HideWeapon'}
if($Recreate){$options+='-Recreate'}
$options | ConvertTo-Json | Set-Content -LiteralPath "$($dir.FullName)/capture.json" -Encoding utf8
& "$project/Tools/Build/Invoke-UEHeavy.ps1" -CommandletArguments $options -OutputPath "$($dir.FullName)/render.log" -ReadOnlyReview -AssetMutex -AllEditors
exit $LASTEXITCODE
