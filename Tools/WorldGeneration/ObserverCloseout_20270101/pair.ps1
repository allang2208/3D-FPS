param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9]{1,22}$')][string]$Batch,
    [ValidateRange(24500,35000)][int]$Port
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$dir="$root/Work/MinerDetailAudit_20270101/$Batch"
if(!$env:FPSGAME_QUEUE_BATCH -or !(Test-Path -LiteralPath "$root/Saved/BuildEditor/QueueV2/Leases/$($env:FPSGAME_QUEUE_BATCH).live")){throw 'V4.2 ticket required'}
if(Test-Path -LiteralPath $dir){throw 'Use a unique non-existent work directory'}
if(Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue){throw "UDP port busy"}
$engine='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$peers=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
New-Item -ItemType Directory -Path $dir|Out-Null
function Start-MinerPeer([string]$Role,[string]$Map,[bool]$Graphics){
    $user="$dir/$Role"
    New-Item -ItemType Directory -Path $user | Out-Null
    $Opts=@(('"'+$root+'/FPSGAME.uproject"'),('"'+$Map+'"'),'-game','-unattended','-NoP4','-NoLiveCoding',
       '-NoSteam','-NoCrashDialog','-NoSound','-NoSplash','-NoScreenMessages','-NoLoadingScreen','-NoAssetRegistryCacheWrite',
       '-SkipStartupMenu','-NoAutoSave','-Multiprocess','-MinerAB','-MinerDetailAudit','-MULTIHOME=127.0.0.1',
       ('-port='+$Port),('-UserDir="'+$user+'/"'),('-ColdSteelProfile=MinerAB_'+$Batch+'_'+$Role),
       ('-abslog="'+$dir+'/'+$Role+'.log"'),'-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False')
    $Opts+='-MinerObservers'
    $Opts+=@('-NullRHI','-ExecCmds="t.MaxFPS 45,NetEmulation.PktLag 45,NetEmulation.PktLoss 1"')
    $P=Start-Process -FilePath $engine -ArgumentList $Opts -WorkingDirectory $root -WindowStyle Hidden -PassThru
    $peers.Add($P)
    Write-Output "$Role id=$($P.Id) graphics=$Graphics" | Out-File "$dir/roles.txt" -Encoding utf8 -Append
    return $P
}
try{
    $server=Start-MinerPeer 'host' '/Engine/Maps/Entry?game=/Script/FPSGAME.MinerAuditMode?listen' $false
    $deadline=(Get-Date).AddSeconds(250)
    do{
        if($server.HasExited){throw "host exit $($server.ExitCode)"}
        if((Test-Path "$dir/host.log") -and (Select-String -LiteralPath "$dir/host.log" -SimpleMatch "MINAB ready" -Quiet)){break}
        Start-Sleep -Milliseconds 700
    }while((Get-Date) -lt $deadline)
    if((Get-Date) -ge $deadline){throw 'Host did not initialize'}
    $guest=Start-MinerPeer 'guest' ('127.0.0.1:'+$Port) $false
    $deadline=(Get-Date).AddSeconds(340)
    while((Get-Date) -lt $deadline -and (!$server.HasExited -or !$guest.HasExited)){
        if($server.HasExited -and !$guest.HasExited -and !$guest.WaitForExit(12000)){throw 'Host ended early'}
        if($guest.HasExited -and !$server.HasExited -and !$server.WaitForExit(15000)){throw 'Guest ended early'}
        Start-Sleep -Milliseconds 680
    }
    foreach($p in $peers){
        if(!$p.HasExited){throw "Peer timeout $($p.Id)"}
        if($p.ExitCode -ne 0){throw "Peer failed $($p.ExitCode)"}
    }
    $ok=Select-String -LiteralPath "$dir/host.log" -SimpleMatch 'MINAB done=1' -Quiet
    $ack=Select-String -LiteralPath "$dir/guest.log" -SimpleMatch 'MINAB received=25' -Quiet
    [ordered]@{batch=$Batch;mode="observer";host=$ok;client=$ack;port=$Port;ticket=$env:FPSGAME_QUEUE_BATCH}|ConvertTo-Json | Set-Content "$dir/summary.json" -Encoding utf8
    if(!$ok -or !$ack){throw "Missing completion or pickup discrepancy in $dir"}
    Write-Output "Miner pair complete $dir"
}finally{
    foreach($p in $peers){
        if(!$p.HasExited -and !$p.WaitForExit(7000)){
            $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)"
            if($live -and $live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Contains($dir) -and $live.CommandLine.Contains('-MinerAB') -and !$p.HasExited){Stop-Process -Id $p.Id}
        }
    }
}
