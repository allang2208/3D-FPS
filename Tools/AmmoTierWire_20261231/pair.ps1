param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Batch,
    [Parameter(Mandatory)][ValidatePattern('^([0-9]|10)(-([0-9]|10))*$')][string]$TierList,
    [int]$Port=27761,[switch]$Weak,[switch]$Pierce,[switch]$SkipProduction
)
$ErrorActionPreference='Stop'
if(!$env:FPSGAME_QUEUE_BATCH){throw 'Use Tools/Build/Invoke-QueuedTask.ps1 -Kind Review for the whole group'}
$project=(Resolve-Path "$PSScriptRoot/../..").Path.Replace('\','/')
$engine='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$dir="$project/Work/AmmoTierWire_20261231/$Batch"
if(Test-Path -LiteralPath $dir){throw 'Use a fresh isolated batch'}
if(Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue){throw 'UDP port in use'}
$ids=@($TierList.Split('-'))
$owned=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
New-Item -ItemType Directory -Path $dir | Out-Null
function Start-TierPeer([string]$Role,[string]$Url) {
    $user="$dir/$Role"
    $cache="$project/Intermediate/CachedAssetRegistry"
    $ref="$cache/CachedAssetRegistry_0.ref"
    $registry="$user/Intermediate/CachedAssetRegistry"
    New-Item -ItemType Directory -Path $registry|Out-Null
    if(Test-Path -LiteralPath $ref){
        $leaf=(Get-Content -LiteralPath $ref -Raw).Trim()
        if($leaf -match '^CachedAssetRegistry_0_[0-9a-f]+\.bin$' -and (Test-Path "$cache/$leaf")){
            Copy-Item -LiteralPath "$cache/$leaf" -Destination $registry
            [IO.File]::WriteAllText("$registry/CachedAssetRegistry_0.ref",$leaf)
            if(Test-Path "$project/Intermediate/CachedAssetRegistryDiscovery.bin"){
                Copy-Item -LiteralPath "$project/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination "$user/Intermediate"
            }
        }
    }
    $arguments=@(('"' + $project + '/FPSGAME.uproject"'),('"'+$Url+'"'),'-game','-nullrhi','-nosound','-nosplash','-unattended',
       '-NoP4','-NoSteam','-ShotgunWireAudit','-AmmoTierWire','-NoCrashDialog','-NoLoadingScreen','-NoAssetRegistryCacheWrite',
       '-NoLiveCoding','-Multiprocess','-multihome=127.0.0.1',('-TierList='+$TierList),
       '-ini:Engine:[/Script/Engine.PhysicsSettings]:DefaultGravityZ=0.0',
       '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
       ('-ColdSteelProfile=ShotgunWireAudit_Tier_'+$Batch+'_'+$Role),('-port='+$Port),('-UserDir="'+$user+'/"'),
       '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
       '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
       '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
       ('-ShotgunWireOutput="'+$dir+'/'+$Role+'.json"'),('-abslog="'+$dir+'/'+$Role+'.log"'),
       '-ExecCmds="fps.body.WorldBodySuppress 1,t.MaxFPS 40"')
    if($Weak){$arguments+='-TierWeak'}
    if($Pierce){$arguments+='-TierPierce'}
    if($SkipProduction){$arguments+='-SkipTierProduction'}
    $peer=Start-Process -FilePath $engine -ArgumentList $arguments -WorkingDirectory $project -PassThru -WindowStyle Hidden
    $owned.Add($peer)
    @{id=$peer.Id;batch=$env:FPSGAME_QUEUE_BATCH;role=$Role;port=$Port;cases=$TierList;weak=$Weak.IsPresent;args=$arguments;time=(Get-Date).ToString('o')} | ConvertTo-Json|Set-Content "$dir/$Role-start.json" -Encoding utf8
    Write-Host "Tier wire $Role started $($peer.Id)"
    return $peer
}
function Wait-TierMarker([string]$Marker,[Diagnostics.Process]$Server,[int]$Limit,[Diagnostics.Process]$Owner=$null) {
    $until=(Get-Date).AddSeconds($Limit)
    while((Get-Date) -lt $until){
        if((Test-Path "$dir/host.log") -and (Select-String -LiteralPath "$dir/host.log" -SimpleMatch $Marker -Quiet)){return}
        if($Server.HasExited){throw "host exited $($Server.ExitCode) before $Marker"}
        if($Owner -and $Owner.HasExited){throw "owner exited $($Owner.ExitCode) before $Marker"}
        Start-Sleep -Milliseconds 800
    }
    throw "missing $Marker"
}
try {
    $server=Start-TierPeer 'host' '/Engine/Maps/Entry?game=/Script/FPSGAME.ShotgunWireAuditGameMode?listen'
    Wait-TierMarker 'SHOTGUN_WIRE_HOST_READY' $server 180
    for($i=0;$i -le $ids.Count;$i++){
        $peer=Start-TierPeer "client$i" ('127.0.0.1:'+$Port)
        if($i -lt $ids.Count){
            Wait-TierMarker "TIER_WIRE reconnect $i case=" $server 375 $peer
        }else{
            Wait-TierMarker 'SHOTGUN_WIRE_RESULT' $server 220 $peer
        }
        if(!$peer.WaitForExit(60000) -or $peer.ExitCode -ne 0){throw "client$i did not exit cleanly"}
        Start-Sleep -Seconds 2
    }
    if(!$server.WaitForExit(60000) -or $server.ExitCode -ne 0){throw "Authority exit failed"}
    $result=Get-Content "$dir/host.json" -Raw -Encoding utf8|ConvertFrom-Json
    $failed=@($result.cases|Where-Object {!$_.passed})
    $stats=[ordered]@{passed=($result.passed -and !$failed.Count);cases=$TierList;clients=$ids.Count+1;rows=$result.cases.Count;failed=$failed.Count;weak=$Weak.IsPresent}
    $stats|ConvertTo-Json | Set-Content "$dir/summary.json" -Encoding utf8
    Write-Host ($stats|ConvertTo-Json -Compress)
    if(!$stats.passed){exit 1}
    exit 0
}finally{
    foreach($p in $owned){
        if(!$p.HasExited -and !$p.WaitForExit(5000)){
            $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)"
            if($live -and $live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Contains($dir) -and $live.CommandLine.Contains('-AmmoTierWire') -and !$p.HasExited){
                Stop-Process -Id $p.Id
                $p.WaitForExit(15000)|Out-Null
            }
        }
    }
}
