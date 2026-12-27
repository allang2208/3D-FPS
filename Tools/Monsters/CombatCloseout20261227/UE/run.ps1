param([ValidateSet('assets','brain','guard','moth','hbwire','mothwire','guardwire')] [string]$Mode='assets',[switch]$Dedicated,[switch]$UseIsolatedLink,[switch]$Prepare,[int]$Lag=55,[int]$Loss=2,[int]$Port=19743)
$ErrorActionPreference='Stop'
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../..')).Replace('\','/')
$work="$base/Work/MonsterCombatCloseout_20261227"
$batch='F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227'
$batch="$batch/Checks"
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$trial="$batch/$stamp-$Mode"
$script='assets.py'
$Wire=$Mode -like '*wire'
$env:MONSTER_READBACK=$trial
$prior=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'"|Where-Object{$_.CommandLine.Replace('\','/').Contains("$work/Host/FPSGAME.uproject")}
if($prior){throw 'The previous isolated host is still open'}
    # Read existing assets from the project. Isolate the loaded modules and all user data.
    $root=$base
    $base="$work/Host"
    if(!(Test-Path "$base/FPSGAME.uproject")){
        New-Item -ItemType Directory -Path "$base/Binaries/Win64" -Force|Out-Null
        Copy-Item -LiteralPath "$root/Config" -Destination $base -Recurse
        foreach($dir in ('Content','Shaders')){
            if((Test-Path "$root/$dir") -and !(Test-Path "$base/$dir")){
                New-Item -ItemType Junction -Path "$base/$dir" -Target "$root/$dir"|Out-Null
            }
        }
        Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination $base
    }
    foreach($plugin in Get-ChildItem -LiteralPath "$root/Plugins" -Directory){
        $dest="$base/Plugins/$($plugin.Name)"
        New-Item -ItemType Directory -Path "$dest/Binaries/Win64" -Force|Out-Null
        Get-ChildItem -LiteralPath $plugin.FullName -File -Filter '*.uplugin'|Copy-Item -Destination $dest -Force
        foreach($dir in ('Content','Shaders','Config','Resources')){
            if((Test-Path "$($plugin.FullName)/$dir") -and !(Test-Path "$dest/$dir")){
                New-Item -ItemType Junction -Path "$dest/$dir" -Target "$($plugin.FullName)/$dir"|Out-Null
            }
        }
        if(Test-Path "$($plugin.FullName)/Binaries/Win64"){
            Get-ChildItem -LiteralPath "$($plugin.FullName)/Binaries/Win64" -File|Where-Object {$_.Extension -in @('.dll','.modules')}|Copy-Item -Destination "$dest/Binaries/Win64" -Force
        }
    }
    if($UseIsolatedLink -and !(Test-Path "$base/Binaries/Win64/UnrealEditor-FPSGAME.dll")){throw 'Missing audit link'}
    Get-ChildItem -LiteralPath "$root/Binaries/Win64" -File|Where-Object {$_.Extension -in @('.dll','.modules','.target') -and $_.Name -match 'Editor' -and !($UseIsolatedLink -and $_.Name -eq 'UnrealEditor-FPSGAME.dll')}|Copy-Item -Destination "$base/Binaries/Win64" -Force
$cmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if($Prepare){return}
$env:TEMP="$work/Temp";$env:TMP=$env:TEMP
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
foreach($p in @($env:TEMP,$trial)){[void][IO.Directory]::CreateDirectory($p)}
$owned=[Collections.Generic.List[Diagnostics.Process]]::new()
$common=@('-nullrhi','-NoShaderCompile','-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile','-NoSteam','-NoCrashDialog',
 '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash','-AssetGatherAll=false','-NoSaveConfig','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',
 "-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT",
 '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False')
function Start-CombatReview([string]$role,[string]$map){
    $user="$work/Users/$stamp/$role"
    New-Item -ItemType Directory -Path "$user/Intermediate" -Force|Out-Null
    if(Test-Path "$root/Intermediate/CachedAssetRegistry"){
        Copy-Item -LiteralPath "$root/Intermediate/CachedAssetRegistry" -Destination "$user/Intermediate" -Recurse
        Copy-Item -LiteralPath "$root/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination "$user/Intermediate"
    }
    $params=@("$base/FPSGAME.uproject")
    if ($Wire){
        # Mark the temporary profile as an Audit profile, otherwise the first-run
        # single-player tutorial correctly rejects an incoming guest.
        if ($Mode -eq 'hbwire'){
            $params+=@('-HandBrainWire','-NoLoadingScreen','-SkipStartupMenu')
            if ($Lag -gt 0) {$params+='-HBWeak'}
            if($role -eq 'client'){$params+='-HBReentryGC'}
        }elseif ($Mode -eq 'guardwire'){$params+='-GuardDropWire'}else{$params+='-MothCombatWire'}
        if ($Dedicated -and $role -eq 'server'){$params+='-server'}
        $params+=@($map,'-game','-multihome=127.0.0.1',"-port=$Port",
            ('-ExecCmds="t.MaxFPS 45,NetEmulation.PktLag '+$Lag+',NetEmulation.PktLoss '+$Loss+'"'))
    }else{
        if($Mode -eq 'guard'){$params+=@('-run=PriestessGuardAudit','-Vault')}
        elseif($Mode -eq 'brain'){$params+='-run=HandBrainSealAudit'}
        elseif($Mode -eq 'moth'){$params+=@('-run=pythonscript',"-script=$root/Tools/Monsters/CrimsonAntlerMoth/CombatR7/audit.py")}
        else{$params+=@('-run=pythonscript',"-script=$PSScriptRoot/$script")}
    }
    $params+=$common
    $params+=@("-UserDir=$user","-ColdSteelProfile=AuditCombatCheck_$stamp$role","-abslog=$trial/$role.log")
    $proc=Start-Process -FilePath $cmd -WindowStyle Hidden -ArgumentList $params -PassThru
    $owned.Add($proc)
    Write-Host "COMBAT_READ $role PID=$($proc.Id)"
    return $proc
}
function Wait-CombatReview($proc,[string]$role,[string]$marker){
    $limit=[DateTime]::UtcNow.AddMinutes(5)
    $log="$trial/$role.log"
    do {
        if(Test-Path -LiteralPath $log){
            $result=Select-String -LiteralPath $log -Pattern $marker|Select-Object -Last 1
            if($result){Write-Host $result.Line; return}
            $err=Select-String -LiteralPath $log -Pattern 'Fatal error:|LogPython: Error: Traceback|MOTH-AUDIT.*FAIL : |MOTH_WIRE_(CLIENT|HOST) passed=0|PG_DROP_(CLIENT|HOST) passed=0|NEW_PLAYER_TUTORIAL kicked remote guest|HBW_INIT failed'|Select-Object -Last 1
            if($err){throw $err.Line}
        }
        if($proc.HasExited){throw "$role exited $($proc.ExitCode). See $log"}
        if([DateTime]::UtcNow -gt $limit){throw "Timeout waiting for $role. See $log"}
        Start-Sleep -Seconds 2
    }while($true)
}
Write-Host "COMBAT_READ_DIR $trial"
# This host has copied modules, no live editor/MCP link, independent UserDir
# and no asset write commands. Only serialize tests of this exact fixture.
if ($base -ne "$root/Work/MonsterCombatCloseout_20261227/Host" -or
    (Get-Item -LiteralPath "$base/Binaries/Win64").LinkType -or
    (Get-Item -LiteralPath "$base/Binaries/Win64/UnrealEditor-FPSGAME.dll").LinkType){throw 'Expected an independent module copy'}
$gate=[Threading.Mutex]::new($false,'Local\FPSGAME-MonsterCombatCloseout_20261227-Isolated')
$held=$false
try {
    $deadline=(Get-Date).AddMinutes(20)
    do{
        if((Get-Date) -gt $deadline){throw 'Isolated fixture or memory busy'}
        try{$held=$gate.WaitOne(60000)}catch [Threading.AbandonedMutexException]{$held=$true}
        if(!$held){continue}
        $info=Get-CimInstance Win32_OperatingSystem
        if(($Wire -and $info.FreeVirtualMemory -gt 27000000 -and $info.FreePhysicalMemory -gt 5500000) -or
            (!$Wire -and $info.FreeVirtualMemory -gt 14200000 -and $info.FreePhysicalMemory -gt 2350000)){break}
        $gate.ReleaseMutex();$held=$false
        Start-Sleep -Seconds 9
    }while($true)
    if($Wire){
        $spec=switch($Mode){
            'hbwire' {@('HandBrainWireMode','HBW_LISTEN','HBW_END','HBW_RX case=howl')}
            'guardwire' {@('GuardDropWireMode','PG_DROP_READY','PG_DROP_HOST passed=1','PG_DROP_CLIENT passed=1')}
            default {@('MothWireMode','MOTH_WIRE_READY','MOTH_WIRE_HOST passed=1','MOTH_WIRE_CLIENT passed=1')}
        }
        $url='/Engine/Maps/Entry?game=/Script/FPSGAME.'+$spec[0]
        if(!$Dedicated){$url+='?listen'}
        $server=Start-CombatReview 'server' $url
        Wait-CombatReview $server 'server' $spec[1]
        $client=Start-CombatReview 'client' "127.0.0.1:$Port"
        Wait-CombatReview $server 'server' $spec[2]
        Wait-CombatReview $client 'client' $spec[3]
    }else{
        $audit=Start-CombatReview 'audit' ''
        Wait-CombatReview $audit 'audit' 'Success - 0 error'
    }
}finally{
    foreach($proc in $owned){
        if(!$proc.WaitForExit(35000)){
            $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($proc.Id)"
            if($live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Replace('\','/').Contains("$base/FPSGAME.uproject") -and $live.CommandLine.Replace('\','/').Contains("$trial/")){
                Stop-Process -Id $proc.Id
                [void]$proc.WaitForExit(15000)
                Write-Host "COMBAT_READ closed owned process after wait $($proc.Id)"
            }
        }
    }
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
