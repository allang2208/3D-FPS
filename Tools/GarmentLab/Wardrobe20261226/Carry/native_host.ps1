$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../../..").Path
$path="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry"
$root="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry/NativeHost"
New-Item -ItemType Directory -Force "$root/Binaries/Win64","$root/Config" | Out-Null
foreach($key in 'Plugins','Content','Shaders'){
    if(!(Test-Path -LiteralPath "$root/$key")){New-Item -ItemType Junction -Path "$root/$key" -Target "$p/$key" | Out-Null}
}
$proj=Get-Content "$p/FPSGAME.uproject" -Raw | ConvertFrom-Json -AsHashtable
$proj.Modules+=@(@{Name='GuardStage';Type='Editor';LoadingPhase='Default'})
$proj | ConvertTo-Json -Depth 24 | Set-Content "$root/FPSGAME.uproject" -Encoding utf8
$modules=Get-Content "$p/Binaries/Win64/UnrealEditor.modules" -Raw | ConvertFrom-Json -AsHashtable
$studio=Get-Content "$path/GuardStage/Binaries/Win64/UnrealEditor.modules" -Raw | ConvertFrom-Json -AsHashtable
if($modules.BuildId -ne $studio.BuildId){throw 'Engine mismatch'}
foreach($dll in $modules.Modules.Values){Copy-Item -LiteralPath "$p/Binaries/Win64/$dll" -Destination "$root/Binaries/Win64/$dll" -Force}
$modules.Modules.GuardStage=$studio.Modules.GuardStage
Copy-Item -LiteralPath "$path/GuardStage/Binaries/Win64/UnrealEditor-GuardStage.dll" -Destination "$root/Binaries/Win64/" -Force
$modules | ConvertTo-Json -Depth 4 | Set-Content "$root/Binaries/Win64/UnrealEditor.modules" -Encoding utf8
Copy-Item -LiteralPath "$path/GuardStage/Config/DefaultEngine.ini" -Destination "$root/Config/" -Force
$feature=Get-Content -LiteralPath "$p/Config/DefaultGame.ini" | Where-Object { $_.StartsWith('+PrimaryAssetTypesToScan=(PrimaryAssetType="GameFeatureData"') }
@('[/Script/Engine.AssetManagerSettings]',$feature) | Set-Content -LiteralPath "$root/Config/DefaultGame.ini" -Encoding ascii
