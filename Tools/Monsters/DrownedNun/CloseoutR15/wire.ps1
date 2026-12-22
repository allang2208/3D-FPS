param([switch]$Nun,[switch]$Lag,[switch]$Dedicated,[int]$Port=19461,[string]$HostReceipt='',[string]$Engine='E:/Program Files (x86)/UE_5.8/Engine')
$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path.Replace('\','/')
$exe="$Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
$label=if ($Dedicated){'Dedicated'}else{'Listen'}
if($Lag){$label+='-Lag'}
$stamp=(Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$kind=if($Nun){'DrownedNun'}else{'BriarHood'}
$run="$project/Saved/Automation/LordsR15/$stamp-$kind-$label"
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
if($HostReceipt){
    $receipt=Get-Content -Raw -LiteralPath $HostReceipt | ConvertFrom-Json
    $project=$receipt.host
    $run+='-Extended'
    if((Get-FileHash -LiteralPath "$project/Binaries/Win64/UnrealEditor-FPSGAME.dll").Hash -ne $receipt.module){throw 'Unexpected isolated host version'}
}
$gateName=if($HostReceipt){'Local\FPSGAME-LordsR15-PrivatePeers'}else{'Local\CodexUeMcp-Port-8000'}
$gate=[Threading.Mutex]::new($false,$gateName)
$held=$false
$owned=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
function Start-BriarPeer([string]$role,[string]$url) {
    New-Item -Type Directory -Path "$run/$role" | Out-Null
    $argsPeer=@("$project/FPSGAME.uproject",$url,'-game','-BriarWire','-unattended','-NoSplash','-NoLiveCoding','-NoP4','-NoAutoSave','-NoSteam','-nullrhi','-nosound','-NoShaderCompile','-NoCrashDialog','-NoTurnkey','-NoAutoSDK','-Multiprocess','-NoAssetRegistryCacheWrite','-NoLoadingScreen','-NoVSync','-NoPSOCache','-NoScreenMessages','-SkipStartupMenu','-MULTIHOME=127.0.0.1','-ExecCmds="t.MaxFPS 45"',"-UserDir=$run/$role/","-ColdSteelProfile=AuditBriar$role$stamp","-abslog=$run/$role.log",
        '-AssetGatherAll=false','-NoPython','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        "-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT")
    if ($role -eq 'host') {
        $argsPeer+="-port=$Port"
        if($Dedicated){$argsPeer+='-server'}
    }
    if($Nun){$argsPeer+='-NunWire'}
    if($Lag){$argsPeer+='-BriarLag'}
    $p=Start-Process -FilePath $exe -ArgumentList $argsPeer -WorkingDirectory $project -WindowStyle Hidden -PassThru
    $owned.Add($p)
    @{process=$p.Id;role=$role;args=$argsPeer;module=$hash} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$run/$role.json"
    return $p
}
try {
    try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$HostReceipt){
    while (Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'FPSGAME.uproject') -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') }){Start-Sleep -Seconds 3}
    if(Get-CimInstance Win32_Process|Where-Object { $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -match 'FPSGAME' }){throw 'Keep active editor intact'}
    }
    while(Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue){$Port++}
    $hash=(Get-FileHash -LiteralPath "$project/Binaries/Win64/UnrealEditor-FPSGAME.dll").Hash
    New-Item -ItemType Directory -Path $run | Out-Null
    Write-Output "Lords wire $run port=$Port hash=$hash"
    $map='/Engine/Maps/Entry?game=/Script/FPSGAME.BriarWireMode'
    if(!$Dedicated){$map+='?listen'}
    $server=Start-BriarPeer host $map
    $deadline=(Get-Date).AddSeconds(320)
    while(!((Test-Path -LiteralPath "$run/host.log") -and (Select-String -Quiet -LiteralPath "$run/host.log" -SimpleMatch 'BH_LISTEN'))) {
        if($server.HasExited -or (Get-Date) -gt $deadline){throw "Host could not start $run"}
        Start-Sleep -Seconds 1
    }
    Write-Output "Host listening"
    $client=Start-BriarPeer guest "127.0.0.1:$Port"
    while(!$server.HasExited -or !$client.HasExited) {
        if((Get-Date) -gt $deadline){throw "Peer timeout $run"}
        if($server.HasExited -and !(Select-String -Quiet -LiteralPath "$run/host.log" -SimpleMatch 'BH_END ok=1')){throw "Host failed $run"}
        if($client.HasExited -and !(Select-String -Quiet -LiteralPath "$run/host.log" -SimpleMatch 'BH_END')){throw "Guest failed $run"}
        Start-Sleep -Seconds 2
    }
    if($client.ExitCode -or $server.ExitCode){throw "Unclean peer exit $run"}
    Write-Output "Peers finished $run"
    $py=(Resolve-Path "$PSScriptRoot/../../../../../_tools/GarmentLab/env/drape/Scripts/python.exe").Path
    $script=if($Nun){'summarize_nun.py'}else{'summarize_briar_r6.py'}
    & $py "$PSScriptRoot/$script" $run
    if($LASTEXITCODE){throw 'No valid report'}
} finally {
    foreach($proc in $owned) {
        if(!$proc.HasExited) {
            $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($proc.Id)"
            if ($live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Contains($run) -and $live.CommandLine.Contains('-BriarWire')) {Stop-Process -Id $proc.Id}
        }
    }
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
