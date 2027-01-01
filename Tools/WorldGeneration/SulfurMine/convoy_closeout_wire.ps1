param([ValidatePattern('^udp[0-9]+$')][string]$Run='udp1',[int]$Port=25698,[switch]$Dedicated)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../..").Path.Replace('\','/')
if(!$env:FPSGAME_QUEUE_BATCH -or !(Test-Path -LiteralPath "$root/Saved/BuildEditor/QueueV2/Leases/$($env:FPSGAME_QUEUE_BATCH).live")){throw 'Queue lease required'}
$engine='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$dir="$root/Saved/Automation/SulfurConvoyPeers/$Run"
if(Test-Path -LiteralPath $dir){throw 'Use a new run id'}
if(Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue){throw 'UDP port occupied'}
New-Item -ItemType Directory -Path $dir -Force|Out-Null
$peers=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
function Start-SulfurConvoyPeer([string]$Role,[string]$Map,[string[]]$Extra) {
    $user="$dir/$Role"
    New-Item -ItemType Directory -Path $user|Out-Null
    $options=@(('"'+$root+'/FPSGAME.uproject"'),('"'+$Map+'"'))+$Extra+@(
        '-nullrhi','-nosound','-nosplash','-unattended','-NoP4','-NoSteam','-NoPython','-NoLoadingScreen','-NoLiveCoding',
        '-NoCrashDialog','-NoShaderCompile','-NoAssetRegistryCacheWrite','-NoAutoSave','-SkipStartupMenu','-Multiprocess',
        '-MULTIHOME=127.0.0.1','-SulfurConvoyPeer','-ExecCmds=fps.Test.SulfurConvoy','-DPCVars=t.MaxFPS=45',
        '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        ('-ColdSteelProfile=ConvoyWire'+$Run+$Role),('-UserDir="'+$user+'/"'),('-abslog="'+$dir+'/'+$Role+'.log"'))
    $proc=Start-Process -FilePath $engine -ArgumentList $options -WorkingDirectory $root -WindowStyle Hidden -PassThru
    $peers.Add($proc)
    return $proc
}
try {
    $level='/Game/GameMaps/DayNight_Lighting?game=/Script/Engine.GameModeBase'
    $type=if($Dedicated){'-server'}else{'-game'}
    $server=Start-SulfurConvoyPeer 'host' ($level+'?listen') @($type,"-port=$Port")
    $until=(Get-Date).AddSeconds(200)
    $ready=$false
    while((Get-Date) -lt $until) {
        if((Test-Path -LiteralPath "$dir/host.log") -and (Select-String -LiteralPath "$dir/host.log" -SimpleMatch 'SCWIRE ready' -Quiet)){$ready=$true;break}
        if($server.HasExited){throw "host exited $($server.ExitCode)"}
        Start-Sleep -Seconds 1
    }
    if(!$ready){throw "No ready signal in $dir"}
    $client=Start-SulfurConvoyPeer 'client' $level @('-game','-SCGuest',"-MPConnect=127.0.0.1:$Port",'-MPConnectDelay=2')
    foreach($peer in $peers) {
        if(!$peer.WaitForExit(400000)){throw "No completion in $dir"}
        if($peer.ExitCode -ne 0){throw "Exit $($peer.ExitCode) in $dir"}
    }
    foreach($role in 'host','client') {
        $lines=(Select-String -LiteralPath "$dir/$role.log" -SimpleMatch 'SCWIRE').Line
        if(!($lines -match 'SCWIRE end step=5')){throw "Incomplete $role in $dir"}
        foreach($phase in 1,2,3,4) {
            $samples=@($lines|Where-Object {$_ -match "SCWIRE mode=\d step=$phase "}|Select-Object -Last 3)
            if($samples.Count -lt 2){throw "Missing samples for $role phase $phase"}
            $samples[-1]
            foreach($sample in $samples){
                $hidden=($phase -eq 3) -or ($role -eq 'host' -and ($Dedicated -or $phase -eq 2))
                if($sample -notmatch 'carts=4 staff=4 '){throw "Missing actors on $role in phase $phase"}
                if($hidden -and $sample -notmatch 'chassis=0 horses=0 bodies=0 suits=0 tools=0 grooms=0 reins=0'){throw "Assets retained on $role in phase $phase"}
                if(!$hidden -and $sample -notmatch 'chassis=4 horses=4 bodies=4 suits=3 tools=3 '){throw "Missing visual assets on $role in phase $phase"}
                if($phase -ne 3 -and $sample -notmatch 'boxes=6 driver=1'){throw "Missing driver or collision on $role in phase $phase"}
                if($phase -eq 3 -and $role -eq 'host' -and $sample -notmatch 'boxes=0 '){throw 'Authority did not suspend collision'}
            }
        }
    }
    Write-Output "SCWIRE verified $dir"
} finally {
    foreach($peer in $peers) {
        if(!$peer.HasExited -and !$peer.WaitForExit(10000)) {
            $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($peer.Id)"
            if($live -and $live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Contains($dir) -and $live.CommandLine.Contains('-SulfurConvoyPeer') -and !$peer.HasExited){Stop-Process -Id $peer.Id}
        }
    }
}
