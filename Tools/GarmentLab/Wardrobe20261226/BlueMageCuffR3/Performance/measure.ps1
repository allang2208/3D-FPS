[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take,
    [ValidateSet(2,4,6,8)][int]$Rounds=4,
    [ValidateSet('Both','ReloadOnly','SwingOnly')][string]$Action='Both'
)
$ErrorActionPreference='Stop'
$project=(Get-Item "$PSScriptRoot/../../../../..").FullName
$dir=New-Item -ItemType Directory -Path "$project/Work/BlueMageCuffR3/$Take" -ErrorAction Stop
$options=@('-run=BlueCuffReview',"-CuffDir=$Take",'-PerfOnly','-CuffPerfR3',"-CuffRounds=$Rounds",
    '-AllowCommandletRendering','-d3d12','-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoAutoSDK',
    '-NoTurnkey','-Multiprocess','-stdout','-FullStdOutLogOutput','-NoVSync',
    '-EV=0.25','-Reach=5','-Side=20','-Top=12','-Macro=51','-EyeX=-7','-EyeY=2','-EyeZ=7','-Pitch=-15','-Yaw=2','-Fov=96')
if($Action -ne 'Both'){$options+="-"+$Action}
$options | ConvertTo-Json | Set-Content -LiteralPath "$($dir.FullName)/capture.json" -Encoding utf8
& "$project/Tools/Build/Invoke-UEHeavy.ps1" -CommandletArguments $options -OutputPath "$($dir.FullName)/render.log" -ReadOnlyReview -AssetMutex -AllEditors
exit $LASTEXITCODE
