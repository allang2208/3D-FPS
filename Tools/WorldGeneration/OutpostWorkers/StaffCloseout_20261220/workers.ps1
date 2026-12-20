# Isolated editor-target processes, loopback only. Never share the live game's UserDir.
param([int]$Port=18987,[switch]$Dedicated,[switch]$Camera,[switch]$Private)
$ErrorActionPreference='Stop'
$root=if(Test-Path -LiteralPath "$PSScriptRoot/../../../FPSGAME.uproject"){(Resolve-Path "$PSScriptRoot/../../..").Path.Replace([char]92,[char]47)}else{(Resolve-Path "$PSScriptRoot/../../../..").Path.Replace([char]92,[char]47)}
$engine='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$caseName=if($Dedicated){"Dedicated"}else{"Listen"}
if($Camera){$caseName="Final"+$caseName}
$hostDir="F:/FPSGAMEData/ArtProduction/OutpostWorkers/StaffCloseout_20261220/$caseName"
$batch=(Get-Date -Format 'yyyyMMdd-HHmmss')
$out="$hostDir/Saved/Automation/WorkerFitPeers/$batch"
New-Item -ItemType Directory -Force "$hostDir/Binaries/Win64",$out | Out-Null
Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination $hostDir -Force
Copy-Item -LiteralPath "$root/Config" -Destination $hostDir -Recurse -Force
foreach ($dll in Get-ChildItem -LiteralPath "$root/Binaries/Win64" -Filter '*.dll' -File){
 Copy-Item -LiteralPath $dll.FullName -Destination "$hostDir/Binaries/Win64" -Force
}
Copy-Item -LiteralPath "$root/Binaries/Win64/UnrealEditor.modules" -Destination "$hostDir/Binaries/Win64" -Force
if($Private) {
 $dll="$PSScriptRoot/PeerModule/UnrealEditor-FPSGAME.dll"
 if(!(Test-Path -LiteralPath $dll)){throw "Missing fixture DLL"}
 Copy-Item -LiteralPath $dll -Destination "$hostDir/Binaries/Win64" -Force
}
if(!(Test-Path "$hostDir/Shaders")){Copy-Item -LiteralPath "$root/Shaders" -Destination $hostDir -Recurse}
foreach($d in 'Content','Plugins'){
 if(!(Test-Path "$hostDir/$d")){New-Item -ItemType Junction -Path "$hostDir/$d" -Target "$root/$d"|Out-Null}
}
Write-Output "PEER_RUN=$out"
function Start-WorkerFitCase([string]$Role,[string]$Map,[string[]]$Extra) {
    $u="$out/$Role"
    New-Item -ItemType Directory -Force $u|Out-Null
    # Seed a private read cache. Never point the child processes at live Intermediate.
    $cache="$root/Intermediate/CachedAssetRegistry"
    if(Test-Path "$cache/CachedAssetRegistry_0.ref"){
        $name=(Get-Content -LiteralPath "$cache/CachedAssetRegistry_0.ref" -Raw).Trim()
        if($name -match '^CachedAssetRegistry_0_[A-Fa-f0-9]{32}\.bin$' -and (Test-Path -LiteralPath "$cache/$name")){
            $child="$u/Intermediate/CachedAssetRegistry"
            New-Item -ItemType Directory -Force $child | Out-Null
            try{
                Copy-Item -LiteralPath "$cache/$name" -Destination $child
                [IO.File]::WriteAllText("$child/CachedAssetRegistry_0.ref",$name)
            }catch{Write-Warning 'Private cache unavailable. Using fresh registry scan.'}
        }
    }
    $params=@("$hostDir/FPSGAME.uproject",$Map)+$Extra+@('-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
             '-WorkerFitPeer','-WFSite','-ExecCmds=fps.Test.WorkerFit','-DPCVars=t.MaxFPS=60','-WFMasonBench','-nullrhi','-MULTIHOME=127.0.0.1','-SkipStartupMenu','-NoLoadingScreen','-NoScreenMessages','-NoPython','-NoPythonStartupScripts','-NoShaderCompile','-asyncstaticmeshcompilation=0','-asyncskinnedassetcompilation=0','-nosound','-nosteam','-NoAudio','-NoSplash','-NoP4','-NoAutoSave','-unattended','-NoLiveCoding','-NoCrashDialog','-NoTurnkey','-NoAutoSDK','-Multiprocess','-NoAssetRegistryCacheWrite',"-UserDir=$u","-abslog=$out/$Role.log","-ColdSteelProfile=WorkerFit$Role$batch")
    if($Camera){$params+=@("-WFMasonCamera")}
    Start-Process -FilePath $engine -ArgumentList $params -WorkingDirectory $hostDir -WindowStyle Hidden -PassThru
}
$map='/Game/GameMaps/DayNight_Lighting'
$opts=if($Dedicated){@('-server',"-port=$Port")}else{@('-game',"-port=$Port")}
$server=Start-WorkerFitCase 'Server' "$map`?listen?game=/Script/Engine.GameModeBase" $opts
$until=(Get-Date).AddSeconds(240)
while((Get-Date) -lt $until){
 if($server.HasExited){throw 'Isolated server exited early'}
 if((Test-Path "$out/Server.log") -and (Select-String -LiteralPath "$out/Server.log" -SimpleMatch 'WFNET ready')){break}
 Start-Sleep -Seconds 2
}
if(!(Select-String -LiteralPath "$out/Server.log" -SimpleMatch 'WFNET ready')){throw 'No ready signal'}
$client=Start-WorkerFitCase 'Client' "$map`?game=/Script/Engine.GameModeBase" @('-game','-WFGuest',"-MPConnect=127.0.0.1:$Port",'-MPConnectDelay=2')
if(!$client.WaitForExit(520000)){throw 'Isolated client timeout'}
if(!$server.WaitForExit(240000)){throw 'Isolated server timeout'}
foreach ($name in 'Server','Client'){
    $lines=Select-String -LiteralPath "$out/$name.log" -SimpleMatch "WFNET"
    $lines|ForEach-Object {$_.Line}|Select-Object -Last 3
    if(!($lines.Line -match 'end stage=3')){throw "$name did not finish"}
}
& python -X utf8 "$PSScriptRoot/check_workers.py" $out
if($LASTEXITCODE -ne 0){throw "Replication checks failed in $out"}
