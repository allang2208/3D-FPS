param([Parameter(Mandatory)][string]$Base,[Parameter(Mandatory)][string]$EngineRoot,[ValidateSet('listen','dedicated','perf')]$Mode='listen',[int]$Port=28849,[string]$Tag="A",[switch]$Side)
$ErrorActionPreference='Stop'
$job="$Base/MainRun/Final"
if ($Side) {$job="$Base/ProbeRun/Final"}
$out="$Base/$Mode$Tag"
New-Item -ItemType Directory -Path $out | Out-Null
$exe="$EngineRoot/Binaries/Win64/UnrealEditor-Cmd.exe"
$processes=[Collections.Generic.List[System.Diagnostics.Process]]::new()
function Start-CourtReviewRole([string]$Role) {
    $limit=(Get-Date).AddMinutes(5)
    # Win32_OperatingSystem reports memory in KiB. Allow for both processes before starting the host.
    $reserveKiB=if($Role -eq 'client'){10MB}else{19MB}
    while((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory -lt $reserveKiB){
        if((Test-Path "$out/abort") -or ($Role -eq 'client' -and $hostProc.HasExited)){throw 'Review interrupted'}
        if ((Get-Date) -gt $limit){throw 'Insufficient system commit for a UE process'}
        Start-Sleep -Seconds 6
    }
    if((Test-Path "$out/abort") -or ($Role -eq 'client' -and $hostProc.HasExited)){throw 'Review interrupted'}
    $url='/Game/GameMaps/Design/L_HedgeMaze_Subject'
    $params=@('-game','-nullrhi','-ExecCmds="t.MaxFPS 25"')
    if($Role -eq 'listen') { $url+='?listen' }
    if($Role -eq 'dedicated') { $params=@('-server','-nullrhi','-ExecCmds="t.MaxFPS 25"') }
    if($Role -eq 'client') { $url="127.0.0.1:$Port" }
    if($Role -eq 'perf') { $params=@('-game','-RenderOffscreen','-windowed','-NoVSync','-ResX=1920','-ResY=1080','-ForceRes','-d3d12','-sm6','-NoScreenMessages') }
    $user="$out/Profile_$Role"
    New-Item -ItemType Directory -Path $user -Force|Out-Null
    $reg="$job/Intermediate/CachedAssetRegistry"
    if (Test-Path "$reg/CachedAssetRegistry_0.ref"){
        New-Item -ItemType Directory -Path "$user/Intermediate" -Force|Out-Null
        Copy-Item -LiteralPath $reg -Destination "$user/Intermediate/CachedAssetRegistry" -Recurse
        Copy-Item -LiteralPath "$job/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination "$user/Intermediate"
    }
    $options=@("$job/FPSGAME.uproject",$url)+$params+@("-UserDir=$user/","-ColdSteelProfile=HMCourt_$Mode$Tag$Role","-abslog=$out/$Role.log","-HCReport=$out","-HCRole=$Role",
        '-multihome=127.0.0.1','-NoAutoSDK','-NoTurnkey','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback','-Multiprocess','-NoAssetRegistryCacheWrite','-NoCrashDialog','-NoLiveCoding','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False','-ClearwaterNoMenu','-SkipStartupMenu','-CWReview','-NoLoadingScreen','-unattended','-NoSplash','-NoSound','-NoSteam','-NoP4','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT')
    if($Role -eq 'listen'){ $options+='-CourtAudit' }
    if($Role -ne 'client'){$options+="-port=$Port"}
    $p=Start-Process -FilePath $exe -WindowStyle Hidden -ArgumentList $options -PassThru -WorkingDirectory $job
    $processes.Add($p)
    $p.Id | Set-Content "$out/$Role.pid"
    return $p
}
try {
    if ($Mode -ne 'perf' -and (Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue)) {throw 'Port occupied'}
    $hostProc=Start-CourtReviewRole $Mode
    $until=(Get-Date).AddSeconds(820)
    if ($Mode -ne 'perf') {
        while(!(Test-Path "$out/ready")) {
            if($hostProc.HasExited -or (Get-Date) -gt $until){throw 'Host not ready'}
            Start-Sleep -Seconds 1
        }
        $guest=Start-CourtReviewRole 'client'
    }
    foreach ($peer in $processes) {
        if (!$peer.WaitForExit([math]::Max(20000,[int]($until-(Get-Date)).TotalMilliseconds))){throw 'Timed out'}
        if ($peer.ExitCode -ne 0){throw "Exit $($peer.Id) / $($peer.ExitCode)"}
    }
    Get-Content "$out/$Mode.txt" -Tail 7
    if ($Mode -ne 'perf') { Get-Content "$out/client.txt" -Tail 8 }
    # UE can return process exit code 0 after a requested abort.
    if (!(Select-String -LiteralPath "$out/$Mode.txt" -SimpleMatch 'END PASS' -Quiet)) {throw "Incomplete $Mode review"}
    if ($Mode -ne 'perf' -and !(Select-String -LiteralPath "$out/client.txt" -SimpleMatch 'END PASS' -Quiet)) {throw 'Incomplete guest review'}
} finally {
    foreach ($peer in $processes) {
        if (!$peer.HasExited) {
            'stop' | Set-Content "$out/abort"
            if (!$peer.WaitForExit(30000)) {
                $owned=Get-CimInstance Win32_Process -Filter "ProcessId=$($peer.Id)"
                if ($owned -and $owned.CommandLine.Contains("-HCReport=$out") -and !$peer.HasExited){Stop-Process -Id $peer.Id}
            }
        }
    }
}
