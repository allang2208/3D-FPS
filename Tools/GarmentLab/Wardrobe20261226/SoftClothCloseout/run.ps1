[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Mesh','BlueGuard','ArchScholar','TemplarBlue')][string]$Scene,
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take='Inventory01'
)
$ErrorActionPreference='Stop'
$project=(Get-Item "$PSScriptRoot/../../../..").FullName
if($Scene -eq 'Mesh'){
    $dir=New-Item -ItemType Directory -Path "$project/Work/SoftClothCloseout/$Take" -ErrorAction Stop
    $options=@('-run=BlueCuffReview','-SoftClothInventory',"-CuffDir=$Take",'-AllowCommandletRendering','-d3d12',
        '-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoTurnkey','-NoAutoSDK','-Multiprocess','-stdout','-FullStdOutLogOutput')
    & "$project/Tools/Build/Invoke-UEHeavy.ps1" -CommandletArguments $options -OutputPath (Join-Path $dir.FullName 'mesh.log') -ReadOnlyReview -AssetMutex -AllEditors
    exit $LASTEXITCODE
}
$pairs=@{BlueGuard=1;ArchScholar=2;TemplarBlue=3}
$scriptPath="$project/Tools/BackpackFit/run_network_review.ps1"
$params=@{WardrobeGuardAudit=$true;SkipBuild=$true;SoftClothPair=$pairs[$Scene];Packs=@('ue_special_duty_backpack')}
& "$project/Tools/Build/Invoke-QueuedTask.ps1" -ScriptPath $scriptPath -Parameters $params -Kind Review -Label "SoftCloth $Scene" -RequiredMB 12288 -RequiredCommitMB 28672
exit $LASTEXITCODE
