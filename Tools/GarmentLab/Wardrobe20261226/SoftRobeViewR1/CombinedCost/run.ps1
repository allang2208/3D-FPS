[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take,
    [switch]$Pilot,
    [switch]$CpuOnly,
    [switch]$Counter,
    [ValidateRange(2,10)][int]$Rounds=4
)
$ErrorActionPreference='Stop'
$project=(Get-Item "$PSScriptRoot/../../../../..").FullName
$dir=New-Item -ItemType Directory -Path "$project/Work/BlueMageCuffR3/$Take" -ErrorAction Stop
$options=@('-run=BlueCuffReview',"-CuffDir=$Take",'-PerfOnly','-CuffPerfR3','-ViewClothCost','-ReloadOnly',
    "-ClothRounds=$Rounds",'-AllowCommandletRendering','-d3d12','-NoLiveCoding','-NoAssetRegistryCacheWrite',
    '-NoSound','-NoAutoSDK','-NoTurnkey','-Multiprocess','-stdout','-FullStdOutLogOutput','-NoVSync','-EV=0.25')
if($Pilot){$options+='-ClothPilot'}
if($CpuOnly){$options+='-ClothCpuOnly'}
if($Counter){$options+='-ClothCounter'}
$options | ConvertTo-Json | Set-Content -LiteralPath "$($dir.FullName)/capture.json" -Encoding utf8
& "$project/Tools/Build/Invoke-UEHeavy.ps1" -CommandletArguments $options -OutputPath "$($dir.FullName)/render.log" -ReadOnlyReview -AssetMutex -AllEditors
exit $LASTEXITCODE
