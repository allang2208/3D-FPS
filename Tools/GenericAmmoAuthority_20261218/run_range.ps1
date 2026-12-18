param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$Batch,[string]$Editor='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe')
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../..").Path.Replace('\','/')
$dir="$root/Work/GenericAmmoAuthority_20261218/$Batch"
if(Test-Path -LiteralPath $dir){throw 'Already used'}
New-Item -ItemType Directory -Path $dir|Out-Null
& "$PSScriptRoot/seed_registry.ps1" -Destination "$dir/user"
$argsList=@(('"'+$root+'/FPSGAME.uproject"'),'/Game/GameMaps/DayNight_Lighting','-game','-nullrhi','-unattended','-noP4','-nosound','-nosplash','-NoSteam',
    '-NoCrashDialog','-InfiniteAmmoAudit','-GenericRangeAudit','-SkipStartupMenu','-ClearwaterNoMenu',
    ('-ColdSteelProfile=InfiniteAmmoAudit_'+$Batch),('-UserDir="'+$dir+'/user/"'),('-abslog="'+$dir+'/range.log"'),'-ExecCmds="t.MaxFPS 40"')
$p=Start-Process -FilePath $Editor -ArgumentList $argsList -PassThru -WindowStyle Hidden -WorkingDirectory $root
if(!$p.WaitForExit(190000)){
    $live=Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)"
    if($live.Name -eq 'UnrealEditor-Cmd.exe' -and $live.CommandLine.Contains($dir) -and $live.CommandLine.Contains('-GenericRangeAudit') -and !$p.HasExited){Stop-Process -Id $p.Id}
    throw 'Range timeout'
}
$cases=(Select-String -LiteralPath "$dir/range.log" -SimpleMatch 'InfiniteAmmoAudit:').Line
$cases
if($p.ExitCode -or ($cases|Select-String 'PASS').Count -ne 9 -or ($cases|Select-String 'FAIL') -or !($cases|Select-String 'COMPLETE')){exit 1}
