$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$id="WeaponSessionCloseout_20261220"
$work=Join-Path $root "Work/$id"
$dest="F:/FPSGAMEData/ArtProduction/$id/Net/FPSGAME"
New-Item -ItemType Directory -Force -Path "$dest/Binaries/Win64","$dest/Config" | Out-Null
Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination "$dest/FPSGAME.uproject" -Force
foreach($name in @('Content','Plugins','Shaders','Source')){
    if(!(Test-Path -LiteralPath "$dest/$name")){New-Item -ItemType Junction -Path "$dest/$name" -Target "$root/$name"|Out-Null}
}
Get-ChildItem -LiteralPath "$root/Config" -File |Where-Object {$_.Extension -in '.ini','.json'}|Copy-Item -Destination "$dest/Config" -Force
Get-ChildItem -LiteralPath "$root/Binaries/Win64" -File |Where-Object {$_.Extension -in '.modules','.dll','.target'}|Copy-Item -Destination "$dest/Binaries/Win64" -Force
$dll="$dest/Binaries/Win64/UnrealEditor-FPSGAME.dll"
if((Get-FileHash -LiteralPath "$root/Binaries/Win64/UnrealEditor-FPSGAME.dll").Hash -ne (Get-FileHash -LiteralPath $dll).Hash){throw 'Module changed during copy'}
(Get-FileHash -LiteralPath $dll).Hash|Set-Content -LiteralPath "$work/net_dll.sha"
