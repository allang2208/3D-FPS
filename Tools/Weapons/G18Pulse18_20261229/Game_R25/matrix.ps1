param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run='matrix1')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$art=if ($env:FPS_ART_DATA){$env:FPS_ART_DATA}else{'F:/FPSGAMEData'}
$task=Split-Path -Leaf (Split-Path -Parent $PSScriptRoot)
$rel="$task/$(Split-Path -Leaf $PSScriptRoot)/$Run"
$user="$project/Work/$rel"
$output="$art/ArtProduction/SourceAssets/Weapons/$rel"
New-Item -ItemType Directory -Path $user|Out-Null
New-Item -ItemType Directory -Path $output|Out-Null
& "$project/Tools/Build/Invoke-UEHeavy.ps1" -ReadOnlyReview -CommandletArguments @('-run=WeaponEquipCameraAudit','-BoltSlapQA','-SmartFeed','-PulseMatrix','-FeedHz=60','-NoRender','-nullrhi','-NoSound','-NoSaveConfig','-NoAssetRegistryCacheWrite',"-UserDir=$user","-Out=$output","-abslog=$output/matrix.log") -OutputPath "$user/output.log"
exit $LASTEXITCODE
