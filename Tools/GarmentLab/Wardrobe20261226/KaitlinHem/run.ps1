[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take,
    [ValidateSet('Breakdown','Compare','Candidate')][string]$Mode='Breakdown',
    [ValidateSet('Cover42','Cover46','Cover48','Cover54')][string]$Cut='Cover46',
    [ValidateRange(2,10)][int]$Rounds=2,
    [switch]$CpuOnly
)
$ErrorActionPreference='Stop'
$project=(Get-Item "$PSScriptRoot/../../../..").FullName
$dir=New-Item -ItemType Directory -Path "$project/Work/BlueMageCuffR3/$Take" -ErrorAction Stop
$options=@('-run=BlueCuffReview',"-CuffDir=$Take",'-PerfOnly','-CuffPerfR3','-ViewClothCost','-ReloadOnly',
    "-ClothRounds=$Rounds","-Hem$Mode","-HemCut=$Cut",'-AllowCommandletRendering','-d3d12','-NoLiveCoding','-NoAssetRegistryCacheWrite',
    '-NoSound','-NoAutoSDK','-NoTurnkey','-Multiprocess','-stdout','-FullStdOutLogOutput','-NoVSync','-EV=0.25')
if($CpuOnly){$options+='-ClothCpuOnly'}
$options | ConvertTo-Json | Set-Content -LiteralPath "$($dir.FullName)/capture.json" -Encoding utf8
& "$project/Tools/Build/Invoke-UEHeavy.ps1" -CommandletArguments $options -OutputPath "$($dir.FullName)/render.log" -ReadOnlyReview -AssetMutex -AllEditors
exit $LASTEXITCODE
