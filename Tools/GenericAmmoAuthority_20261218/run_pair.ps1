param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$Batch,
      [int]$Port=20471,[switch]$Weak,
      [string]$Editor="E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
$ErrorActionPreference="Stop"
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../..").Path.Replace('\','/')
$project="$root/FPSGAME.uproject"
if(!(Test-Path -LiteralPath $project)){throw 'Project missing'}
$dir="$root/Work/GenericAmmoAuthority_20261218/$Batch"
if(Test-Path -LiteralPath $dir){throw 'Batch previously used'}
if(Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue){throw "UDP port occupied"}
New-Item -ItemType Directory -Path $dir|Out-Null
$owned=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
function Start-MagazineTestPeer([string]$Role,[string]$Url) {
    $profile="ShotgunWireAudit_Mag_"+$Batch+"_"+$Role
    & "$PSScriptRoot/seed_registry.ps1" -Destination "$dir/$Role"
    $arguments=@(('"' + $project + '"'),('"'+$Url+'"'),'-game','-nullrhi','-nosound','-nosplash','-unattended','-NoP4','-NoSteam',
       '-ShotgunWireAudit','-GenericMagazineWire','-NoCrashDialog','-NoLoadingScreen',
       '-ini:Engine:[/Script/Engine.PhysicsSettings]:DefaultGravityZ=0.0',
       '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
       ('-ColdSteelProfile='+$profile),('-port='+$Port),('-UserDir="'+$dir+'/'+$Role+'/"'),
       ('-ShotgunWireOutput="'+$dir+'/'+$Role+'.json"'),('-abslog="'+$dir+'/'+$Role+'.log"'),
       '-ExecCmds="fps.body.WorldBodySuppress 1,t.MaxFPS 35"')
    if($Weak){$arguments+='-MagazineWeak'}
    $p=Start-Process -FilePath $Editor -ArgumentList $arguments -WorkingDirectory $root -PassThru -WindowStyle Hidden
    $owned.Add($p)
    @{role=$Role;id=$p.Id;arguments=$arguments;started=(Get-Date).ToString('o')}|ConvertTo-Json|Set-Content -LiteralPath "$dir/$Role-launch.json" -Encoding utf8
    return $p
}
function Wait-MagazineTestMarker([string]$Role,[string]$Marker,[Diagnostics.Process]$Peer,[int]$Limit=150) {
    $until=(Get-Date).AddSeconds($Limit)
    while((Get-Date) -lt $until){
        if((Test-Path -LiteralPath "$dir/$Role.log") -and (Select-String -LiteralPath "$dir/$Role.log" -SimpleMatch $Marker -Quiet)){return}
        if($Peer.HasExited){throw "$Role exited $($Peer.ExitCode) before $Marker"}
        Start-Sleep -Milliseconds 700
    }
    throw "$Role missing $Marker"
}
try {
    $server=Start-MagazineTestPeer 'host' '/Engine/Maps/Entry?game=/Script/FPSGAME.ShotgunWireAuditGameMode?listen'
    Wait-MagazineTestMarker 'host' 'SHOTGUN_WIRE_HOST_READY' $server
    $client=Start-MagazineTestPeer 'client' ('127.0.0.1:'+$Port)
    Wait-MagazineTestMarker 'host' 'MAG_WIRE disconnect after virtual shot' $server 200
    if(!$client.WaitForExit(45000)){throw 'First client did not exit'}
    Start-Sleep -Seconds 2
    $rejoin=Start-MagazineTestPeer 'rejoin' ('127.0.0.1:'+$Port)
    Wait-MagazineTestMarker 'host' 'SHOTGUN_WIRE_RESULT' $server 150
    foreach($peer in $owned){if(!$peer.WaitForExit(45000)){throw 'Test did not exit'};if($peer.ExitCode -ne 0){throw "Exit $($peer.ExitCode)"}}
    $report=Get-Content -LiteralPath "$dir/host.json" -Raw|ConvertFrom-Json
    $ok=$report.passed -and $report.cases.Count -eq 11
    foreach($name in @('client','rejoin')){
        $r=Get-Content -LiteralPath "$dir/$name.json" -Raw | ConvertFrom-Json
        $ok=$ok -and $r.passed -and ($r.cases.Count -eq $(if($name -eq 'client'){7}else{4}))
    }
    $receipt=@{passed=$ok;udpPort=$Port;cases=$report.cases.Count;weak=$Weak.IsPresent;clientReplaced=($client.Id -ne $rejoin.Id);nullRhi=$true}
    $receipt|ConvertTo-Json|Set-Content -LiteralPath "$dir/receipt.json" -Encoding utf8
    $receipt|ConvertTo-Json
    if(!$ok){exit 1}
} finally {
    foreach($peer in $owned){
        if(!$peer.HasExited -and !$peer.WaitForExit(5000)){
            $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($peer.Id)"
            if($live -and $live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Contains($dir) -and
                $live.CommandLine.Contains('-GenericMagazineWire') -and !$peer.HasExited){Stop-Process -Id $peer.Id}
        }
    }
}
