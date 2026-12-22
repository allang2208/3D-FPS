param([string]$Data='F:/FPSGAMEData')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$batch="$Data/ArtProduction/DrownedNun/20261222-CloseoutR15"
$dest="$batch/Peers/FPSGAME"
$bin="$dest/Binaries/Win64"
$live="$project/Binaries/Win64/UnrealEditor-FPSGAME.dll"
if(Test-Path -LiteralPath $dest){throw 'Protect existing isolated host'}
$hash=(Get-FileHash -LiteralPath $live).Hash
New-Item -ItemType Directory -Path $bin,"$dest/Content/Monsters"|Out-Null
Copy-Item -LiteralPath "$project/FPSGAME.uproject" -Destination $dest
Copy-Item -LiteralPath "$project/Config" -Recurse -Destination "$dest/Config"
New-Item -ItemType Junction -Path "$dest/Plugins" -Target (Resolve-Path "$project/Plugins").Path|Out-Null
foreach($name in @('UnrealEditor.modules','UnrealEditor-ResidentHairStencil.dll','UnrealEditor-FPSGAME.dll')){
    Copy-Item -LiteralPath "$project/Binaries/Win64/$name" -Destination $bin
}
if((Get-FileHash -LiteralPath "$bin/UnrealEditor-FPSGAME.dll").Hash -ne $hash){throw 'Engine module changed while copying'}
foreach($name in 'BriarHood','DrownedNun'){
    Copy-Item -Recurse -LiteralPath "$project/Content/Monsters/$name" -Destination "$dest/Content/Monsters/$name"
}
# All other content is mounted only for loading. No changes outside the two private monster folders.
foreach($folder in 'Content','Content/Monsters'){
    $src=Get-Item -LiteralPath "$project/$folder"
    $base=if($src.LinkType){$src.Target}else{$src.FullName}
    foreach($entry in Get-ChildItem -LiteralPath $base -Directory){
        $dir="$dest/$folder/$($entry.Name)"
        if(!(Test-Path -LiteralPath $dir) -and $entry.Name -notin @('Developers','__ExternalActors__','__ExternalObjects__')){
            New-Item -ItemType Junction -Path $dir -Target $entry.FullName|Out-Null
        }
    }
}
@{module=$hash;host=$dest;game_tested=$false;stamp=(Get-Date -Format s)}|ConvertTo-Json| Set-Content -LiteralPath "$batch/peer.json" -Encoding utf8
Write-Host "Isolated $dest $hash"
