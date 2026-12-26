param([switch]$Dedicated,[switch]$Lag,[int]$Port=19847,[switch]$PrepareOnly,[string]$PinnedHash='')
$ErrorActionPreference='Stop'
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..')).Replace('\','/')
$work="$base/Work/HandBrainCloseout"
$project="$work/Peers"
$engine='E:/Program Files (x86)/UE_5.8/Engine'
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
$exe="$engine/Binaries/Win64/UnrealEditor-Cmd.exe"
$batch='F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226'
$env:TEMP="$work/Temp";$env:TMP=$env:TEMP
$label=if($Dedicated){'dedicated'}else{'listen'}
if($Lag){$label+='-weak'}
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$run="$batch/$label-$stamp"
$hostModule="$project/Binaries/Win64/UnrealEditor-FPSGAME.dll"
$gate=[Threading.Mutex]::new($false,'Local\FPSGAME-HandBrainCloseout-PrivatePeers')
$held=$false
$owned=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
function Start-HandBrainPeer([string]$role,[string]$url){
    $a=@("$project/FPSGAME.uproject",$url,'-game','-HandBrainWire','-unattended','-NoSplash','-NoLiveCoding','-NoP4','-NoAutoSave','-NoSteam','-nullrhi','-nosound','-NoShaderCompile','-NoCrashDialog','-NoTurnkey','-NoAutoSDK','-Multiprocess','-NoAssetRegistryCacheWrite','-NoLoadingScreen','-NoVSync','-NoPSOCache','-NoScreenMessages','-SkipStartupMenu','-MULTIHOME=127.0.0.1','-ExecCmds="t.MaxFPS 45"',"-UserDir=$work/$role/","-ColdSteelProfile=AuditHandBrain$role$stamp","-abslog=$run/$role.log",
        '-AssetGatherAll=false','-NoPython','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',
        '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        "-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT")
    if($role -eq 'host'){
        $a+="-port=$Port"
        if($Dedicated){$a+='-server'}
    }
    if($Lag){$a+='-HBWeak'}
    if($role -eq 'guest'){$a+='-HBReentryGC'}
    $p=Start-Process -FilePath $exe -ArgumentList $a -WorkingDirectory $project -WindowStyle Hidden -PassThru
    $owned.Add($p)
    @{pid=$p.Id;role=$role;url=$url;module=$hash;dedicated=$Dedicated.IsPresent;weak=$Lag.IsPresent} | ConvertTo-Json|Set-Content -LiteralPath "$run/$role.json" -Encoding utf8
    return $p
}
try{
    try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
    if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'"|Where-Object {$_.CommandLine -match 'HandBrainWire'}){throw 'Audit already running'}
    if(!(Test-Path -LiteralPath "$project/FPSGAME.uproject")){
        New-Item -ItemType Directory -Path "$project/Binaries/Win64",$env:TEMP -Force|Out-Null
        foreach($n in 'Plugins','Content'){New-Item -ItemType Junction -Path "$project/$n" -Target "$base/$n"|Out-Null}
        foreach($n in 'Shaders','Config'){Copy-Item -LiteralPath "$base/$n" -Destination $project -Recurse}
        Get-ChildItem -LiteralPath "$base/Binaries/Win64" -File |Where-Object {$_.Extension -in '.dll','.modules' -and $_.Name -ne 'UnrealEditor-FPSGAME.dll'} |ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination "$project/Binaries/Win64"}
        Copy-Item -LiteralPath "$base/FPSGAME.uproject" -Destination $project
    }
    foreach($who in 'host','guest','AuditUser'){
        $inter="$work/$who/Intermediate"
        if(!(Test-Path -LiteralPath "$inter/CachedAssetRegistry")){
            New-Item -ItemType Directory -Path $inter -Force|Out-Null
            Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistry" -Destination $inter -Recurse
            Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination $inter
        }
    }
    if($PrepareOnly){return}
    $sourceModule="$base/Binaries/Win64/UnrealEditor-FPSGAME.dll"
    if($PinnedHash){$sourceModule="$work/Pinned/UnrealEditor-FPSGAME.dll"}
    $hash=(Get-FileHash -LiteralPath $sourceModule).Hash
    if($PinnedHash -and $PinnedHash -ne $hash){throw 'Different pinned module'}
    Copy-Item -LiteralPath $sourceModule -Destination $hostModule
    if((Get-FileHash -LiteralPath $hostModule).Hash -ne $hash){throw 'Inconsistent module copy'}
    while(Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue){$Port++}
    New-Item -ItemType Directory -Path $run|Out-Null
    Write-Output "HBW $run port=$Port hash=$hash"
    $url='/Engine/Maps/Entry?game=/Script/FPSGAME.HandBrainWireMode'
    if(!$Dedicated){$url+='?listen'}
    $server=Start-HandBrainPeer host $url
    $end=(Get-Date).AddMinutes(9)
    while(!((Test-Path -LiteralPath "$run/host.log") -and (Select-String -Quiet -LiteralPath "$run/host.log" -SimpleMatch 'HBW_LISTEN'))){
        if($server.HasExited -or (Get-Date) -gt $end){throw "Server launch failed $run"}
        Start-Sleep -Seconds 1
    }
    $client=Start-HandBrainPeer guest "127.0.0.1:$Port"
    while(!$client.HasExited -or !$server.HasExited){
        if((Get-Date) -gt $end){throw "Timeout $run"}
        if($server.HasExited -and !(Select-String -Quiet -LiteralPath "$run/host.log" -SimpleMatch 'HBW_END')){throw 'Server stopped'}
        if($client.HasExited -and !(Select-String -Quiet -LiteralPath "$run/guest.log" -SimpleMatch 'HBW_RX case=howl')){throw 'Client stopped'}
        Start-Sleep -Seconds 2
    }
    if($client.ExitCode -or $server.ExitCode){throw 'Exit error'}
    & (Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source -B "$PSScriptRoot/summarize.py" $run
    exit $LASTEXITCODE
}finally{
    foreach($p in $owned){
        if(!$p.HasExited){
            $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)"
            if($live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Contains($run) -and $live.CommandLine.Contains('-HandBrainWire')){Stop-Process -Id $p.Id -ErrorAction SilentlyContinue}
        }
    }
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
