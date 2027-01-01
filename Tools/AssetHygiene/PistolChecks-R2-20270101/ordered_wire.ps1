param([Parameter(Mandatory)][ValidatePattern('^(Wire|Laser)R[0-9]+$')][string]$Run)
$isLaserDelta=$Run.StartsWith('Laser')
$ErrorActionPreference='Stop'
if (!$env:FPSGAME_QUEUE_BATCH) {throw 'Requires Invoke-QueuedTask.ps1 -Kind Review -AssetMutex'}
$projectRoot=(Get-Item -LiteralPath (Join-Path $PSScriptRoot '../../..')).FullName
$game=Join-Path $projectRoot 'FPSGAME.uproject'
$editor='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$work=Join-Path $projectRoot "Work/PistolChecks-R2-20270101/$Run"
$proof=Join-Path $projectRoot "Docs/Production/PistolChecks-R2-20270101/$Run"
if ((Test-Path -LiteralPath $work) -or (Test-Path -LiteralPath $proof)) {throw 'Already attempted. Use only for a separate authorized review.'}
New-Item -ItemType Directory -Path $work,$proof | Out-Null
$port=19972
if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveUdpListeners().Port -contains $port) {throw 'Local test port busy.'}
$peers=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
function Start-PistolAuditPeer([string]$key,[string]$map) {
    $flags=@(('"' + $game + '"'),('"'+$map+'"'),'-game','-nullrhi','-nosound','-Unattended','-NoSplash','-NoLiveCoding','-NoSaveConfig',
        '-NoTurnkey','-NoAutoSDK','-nop4','-NoAssetRegistryCacheWrite','-Multiprocess','-NoCrashDialog',
        '-ShotgunWireAudit','-PistolPresentationWire','-PistolOrderedWire','-MULTIHOME=127.0.0.1',('-port='+$port),
        '-ini:Engine:[/Script/Engine.PhysicsSettings]:DefaultGravityZ=0.0',
        '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        ('-ColdSteelProfile=ShotgunWireAudit_Pistol_'+$Run+'_'+$key),
        ('-UserDir="'+$work+'/'+$key+'/"'),('-abslog="'+$work+'/'+$key+'.log"'),
        ('-ShotgunWireOutput="'+$proof+'/'+$key+'.json"'),'-ExecCmds="t.MaxFPS 30"')
    if($isLaserDelta){$flags+='-PistolLaserDelta'}
    $peer=Start-Process -FilePath $editor -ArgumentList $flags -WindowStyle Hidden -PassThru
    $peers.Add($peer)
    return $peer
}
function Wait-PistolAuditMarker([string]$tag,[int]$minutes) {
    $deadline=(Get-Date).AddMinutes($minutes)
    while ((Get-Date) -lt $deadline) {
        if ((Test-Path -LiteralPath "$work/host.log") -and (Select-String -LiteralPath "$work/host.log" -SimpleMatch $tag -Quiet)) {return}
        if ($server.HasExited) {throw "Audit host exited before $tag"}
        Start-Sleep -Seconds 2
    }
    throw "No $tag before timeout"
}
try {
    $server=Start-PistolAuditPeer 'host' '/Engine/Maps/Entry?game=/Script/FPSGAME.ShotgunWireAuditGameMode?listen'
    Wait-PistolAuditMarker 'SHOTGUN_WIRE_HOST_READY' 4
    $client=Start-PistolAuditPeer 'client' "127.0.0.1:$port"
    Wait-PistolAuditMarker 'PISTOL_WIRE_REJOIN_READY' 12
    if (!$client.WaitForExit(60000)){throw 'First client has not exited'}
    $rejoin=Start-PistolAuditPeer 'rejoin' "127.0.0.1:$port"
    Wait-PistolAuditMarker 'SHOTGUN_WIRE_RESULT' 4
    foreach ($peer in $peers) {if (!$peer.WaitForExit(90000)){throw 'Peer did not exit normally'}}
    $result=Get-Content -Raw -LiteralPath "$proof/host.json" | ConvertFrom-Json
    $a=Get-Content -Raw -LiteralPath "$proof/client.json" | ConvertFrom-Json
    $b=Get-Content -Raw -LiteralPath "$proof/rejoin.json" | ConvertFrom-Json
    $initial=if ($isLaserDelta){6}else{36}
    $ok=$result.passed -and $a.passed -and $b.passed -and $result.cases.Count -eq ($initial+4) -and $a.cases.Count -eq $initial -and $b.cases.Count -eq 4
    @{passed=$ok;ticket=$env:FPSGAME_QUEUE_BATCH;host=$result.cases.Count;client=$a.cases.Count;rejoin=$b.cases.Count;rendered=$false;port=$port} | ConvertTo-Json |Set-Content -LiteralPath "$proof/receipt.json" -Encoding utf8
    if (!$ok){exit 1}
    exit 0
} finally {
    foreach ($peer in $peers) {
        if (!$peer.HasExited -and !$peer.WaitForExit(15000)) {
            $desc=Get-CimInstance Win32_Process -Filter "ProcessId=$($peer.Id)"
            if ($desc.Name -eq 'UnrealEditor-Cmd.exe' -and $desc.CommandLine.Contains($work) -and $desc.CommandLine.Contains('-PistolOrderedWire')) {
                Stop-Process -Id $peer.Id
                [void]$peer.WaitForExit(30000)
            }
        }
    }
}
