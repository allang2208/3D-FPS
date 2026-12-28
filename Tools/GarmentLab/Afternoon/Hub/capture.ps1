# Explicit God Space review only. A unique user directory, profile and off-screen viewport.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]{1,30}$')][string]$Take,
      [string]$Editor='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
      [switch]$Stills)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path.Replace('\','/')
$sandbox="$root/Work/Afternoon/Hub-20261227/$Take"
$dest="F:/FPSGAMEData/ArtReviews/Afternoon/20261227-GodSpace/$Take"
if((Test-Path -LiteralPath $sandbox) -or (Test-Path -LiteralPath $dest)){throw 'Choose a fresh isolated take name'}
New-Item -ItemType Directory -Path "$sandbox/user","$dest"|Out-Null
$registry="$root/Intermediate/CachedAssetRegistry"
if(Test-Path -LiteralPath "$registry/CachedAssetRegistry_0.ref"){
    $index=(Get-Content -Raw -LiteralPath "$registry/CachedAssetRegistry_0.ref").Trim()
    if($index -match '^CachedAssetRegistry_0_[0-9a-f]+\.bin$' -and (Test-Path -LiteralPath "$registry/$index")){
        $folder="$sandbox/user/Intermediate/CachedAssetRegistry"
        New-Item -ItemType Directory -Path $folder -Force|Out-Null
        Copy-Item -LiteralPath "$registry/$index" -Destination "$folder/$index"
        [IO.File]::WriteAllText("$folder/CachedAssetRegistry_0.ref",$index)
        if(Test-Path -LiteralPath "$registry/CachedAssetRegistryDiscovery.bin"){
            Copy-Item -LiteralPath "$registry/CachedAssetRegistryDiscovery.bin" -Destination $folder
        }
    }
}
$log="$dest/runtime.log"
$opts=@(('"'+$root+'/FPSGAME.uproject"'),'/Game/GameMaps/DayNight_Lighting','-game','-RenderOffscreen','-windowed','-ResX=960','-ResY=960','-ForceRes',
    '-unattended','-nosound','-nosplash','-nop4','-NoSteam','-NoLiveCoding','-NoTurnkey','-NoAutoSDK','-NoCrashDialog',
    '-Multiprocess','-NoAssetRegistryCacheWrite','-NoPythonPipInstall','-SkipStartupMenu','-ClearwaterNoMenu',
    '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
    '-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False',
    '-AfternoonMotionReview',("-ColdSteelProfile=AfternoonAudit_"+$Take),('-AfternoonDir="'+$dest+'"'),
    ('-UserDir="'+$sandbox+'/user/"'),('-abslog="'+$log+'"'),'-ExecCmds="r.VSync 0,t.MaxFPS 30"')
if($Stills){$opts+='-AfternoonStills'}
$p=Start-Process -FilePath $Editor -ArgumentList $opts -PassThru -WindowStyle Hidden -WorkingDirectory $root
Write-Output "Afternoon review $Take PID $($p.Id)"
if(!$p.WaitForExit(480000)){
    $ours=Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)"
    if($ours.Name -eq 'UnrealEditor-Cmd.exe' -and $ours.CommandLine.Contains($dest) -and $ours.CommandLine.Contains('-AfternoonMotionReview') -and !$p.HasExited){
        Stop-Process -Id $p.Id
    }
    throw 'Review timeout'
}
if(Test-Path $log){Select-String -LiteralPath $log -Pattern "AFTERNOON_PLAZA|AFTERNOON_REVIEW|Fatal error" |ForEach-Object {$_.Line}|Select-Object -Last 8}
if($p.ExitCode -ne 0 -or !(Test-Path -LiteralPath "$dest/plaza.png")){throw "Incomplete capture. See $log"}
Write-Output $dest
