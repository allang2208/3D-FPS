param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]{1,20}$')][string]$Batch,
    [ValidateRange(22001,40000)][int]$Port=28146,[switch]$Dedicated,[switch]$Weak)
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../..").Path.Replace('\','/')
if(!$env:FPSGAME_QUEUE_BATCH -or !(Test-Path -LiteralPath "$project/Saved/BuildEditor/QueueV2/Leases/$($env:FPSGAME_QUEUE_BATCH).live")){throw 'A live V4.2 ticket is required'}
$engine='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$dir="$project/Work/OutpostCombatCloseout_20261231/$Batch"
if(Test-Path -LiteralPath $dir){throw 'A fresh isolated directory is required'}
if(Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue){throw 'UDP port in use'}
$owned=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
New-Item -ItemType Directory -Path $dir | Out-Null
function Start-CampParticipant([string]$Role,[string]$URL,[string]$Type) {
    $user="$dir/$Role"
    New-Item -ItemType Directory -Path $user|Out-Null
    $cmd='t.MaxFPS 30,fps.body.WorldBodySuppress 1'
    if ($Weak) { $cmd+=',NetEmulation.PktLag 60,NetEmulation.PktLoss 2' }
    $argsUE=@(('"' + $project + '/FPSGAME.uproject"'),('"'+$URL+'"'),$Type,'-nullrhi','-nosound','-nosplash','-unattended',
       '-NoP4','-NoSteam','-NoCrashDialog','-NoLoadingScreen','-NoAssetRegistryCacheWrite','-NoAutoSave',
       '-SkipStartupMenu','-NoLiveCoding','-Multiprocess','-multihome=127.0.0.1','-OutpostPaymentAudit',
       '-ini:Engine:[/Script/Engine.PhysicsSettings]:DefaultGravityZ=0.0',
       '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
       ('-ColdSteelProfile=CampAudit_'+$Batch+'_'+$Role),('-port='+$Port),('-UserDir="'+$user+'/"'),
       ('-abslog="'+$dir+'/'+$Role+'.log"'),('-ExecCmds="'+$cmd+'"'))
    $peer=Start-Process -FilePath $engine -ArgumentList $argsUE -WorkingDirectory $project -PassThru -WindowStyle Hidden
    $owned.Add($peer)
    return $peer
}
function Wait-CampCheckpoint([string]$Name,[string]$Mark,[int]$Limit){
    $until=(Get-Date).AddSeconds($Limit)
    while((Get-Date) -lt $until) {
        $f="$dir/$Name.log"
        if(Test-Path -LiteralPath $f){
            $log=Get-Content -LiteralPath $f -Tail 160
            if ($log -match 'CAMPWIRE (host|client)_done=0|Fatal error:') {throw "Failure in $f"}
            if ($log -match $Mark){return}
        }
        if ($hostPeer.HasExited){throw "Host exited before $Mark"}
        Start-Sleep -Seconds 1
    }
    throw "Missing $Mark on $Name"
}
try {
    $type=if($Dedicated){'-server'}else{'-game'}
    $hostPeer=Start-CampParticipant 'host' '/Engine/Maps/Entry?game=/Script/FPSGAME.OutpostReviewMode?listen' $type
    Wait-CampCheckpoint 'host' 'CAMPWIRE ready' 200
    foreach($role in @('guest','rejoin')){
        $client=Start-CampParticipant $role ('127.0.0.1:'+$Port) '-game'
        if(!$client.WaitForExit(195000)){throw "$role timeout"}
        if(!(Select-String -LiteralPath "$dir/$role.log" -SimpleMatch 'CAMPWIRE client_done=1' -Quiet)){throw "$role missing acknowledgement"}
    }
    if (!$hostPeer.WaitForExit(50000)){throw 'Host timeout'}
    if(!(Select-String -LiteralPath "$dir/host.log" -SimpleMatch 'CAMPWIRE host_done=1' -Quiet)){throw 'Host missing acknowledgement'}
    Write-Output "CAMPWIRE passed $dir"
} finally {
    foreach($p in $owned) {
        if(!$p.HasExited -and !$p.WaitForExit(7000)){
            $proc=Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)"
            if($proc.Name -eq 'UnrealEditor-Cmd.exe' -and $proc.CommandLine.Contains($dir) -and $proc.CommandLine.Contains('-OutpostPaymentAudit') -and !$p.HasExited){
                Stop-Process -Id $p.Id
            }
        }
    }
    Get-ChildItem -Path $dir -Filter '*.log'|Select-String -Pattern 'CAMPWIRE'|ForEach-Object {$_.Line}|Set-Content -Encoding UTF8 -LiteralPath "$dir/summary.txt"
}
