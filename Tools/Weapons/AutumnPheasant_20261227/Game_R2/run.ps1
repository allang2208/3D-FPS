param([ValidateSet('Import','Review','Desk','FactoryDesk','Station')][string]$Stage='Import')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$w=Join-Path $project 'Work/AutumnPheasant_20261227/Game_R2'
$log="$w/$Stage-$(Get-Date -Format yyyyMMdd-HHmmss).log"
$paramsUE=if($Stage -eq 'Import'){
    @('/Engine/Maps/Entry','-run=pythonscript',"-script=$PSScriptRoot/import_ue.py",'-nullrhi')
}elseif($Stage -eq 'Station'){
    @('/Engine/Maps/Entry','-run=ArtisanStageReview','-AllowCommandletRendering','-RenderOffscreen','-d3d12','-RefitAnchorAudit','-AuditFilter=ue_725','-AuditShots',"-Output=$w/Review/Station")
}elseif($Stage -eq 'Review'){
    @('/Engine/Maps/Entry','-run=ColdSteelWeaponIconCatalog','-Definition=ue_725','-AllowCommandletRendering','-RenderOffscreen','-d3d12',"-BatchFile=$w/batch.txt","-OutputDirectory=$w/Review")
}else{
    $deskArgs=@('/Engine/Maps/Entry','-run=ArtisanStageReview','-AllowCommandletRendering','-RenderOffscreen','-d3d12','-Desk','-DebugDesk','-AnchorReview','-AnchorItem=ue_725','-Review725','-DeskWidth=1920','-DeskHeight=1080',"-Output=$w/Review/$Stage")
    if ($Stage -eq 'Desk') { $deskArgs+=@('-ReviewOptic=panoramic_red_dot','-ReviewTactical=blessed_laser') }
    $deskArgs
}
$paramsUE+=@('-nosound','-Multiprocess','-NoAssetRegistryCacheWrite',"-abslog=$log")
Write-Output "Log $log"
& "$project/Tools/Build/Invoke-UEHeavy.ps1" -CommandletArguments $paramsUE -OutputPath "$log.stdout" -AssetMutex
exit $LASTEXITCODE
