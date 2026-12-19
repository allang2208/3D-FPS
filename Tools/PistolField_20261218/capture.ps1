param([string]$Run='SingleA',[string]$Pairs='ue_m1911~ue_pit_viper2011',[string]$Map='/Game/Weapons/M4InfimaRigV4/Preview/L_M4RigValidation',[int]$Fps=30)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
if($Run -notmatch '^[A-Za-z0-9_-]+$' -or $Pairs -notmatch '^[A-Za-z0-9_+~-]+$'){throw 'Invalid capture name'}
$work=Join-Path $root "Work/PistolField_20261218/$Run"
$dest="F:/FPSGAMEData/ArtReviews/PistolField_20261218/$Run"
$profile='RifleSprintAudit-PV'+[guid]::NewGuid().ToString('N').Substring(0,10)
$user=Join-Path $work $profile
New-Item -ItemType Directory -Path $user,$dest -Force|Out-Null
New-Item -ItemType Directory -Path $work -Force | Out-Null
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(5))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'Bridge busy'}
    $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {!$_.CommandLine -or $_.CommandLine -match 'FPSGAME\.uproject|\sFPSGAME(\s|$)'}
    if($busy){throw 'Project active'}
    $opts=@("$root/FPSGAME.uproject",$Map,'-game','-RenderOffscreen','-unattended','-windowed','-ResX=1024','-ResY=576','-ForceRes','-d3d12','-nop4','-nosplash','-nosound','-NoLiveCoding','-Multiprocess','-UseFixedTimeStep',"-FPS=$Fps",'-FixedSeed','-SkipStartupMenu','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-GunplayAudit','-RifleSprintAudit','-PistolFieldCapture',"-FieldPairs=$Pairs","-FieldPath=$dest","-ColdSteelProfile=$profile","-UserDir=$user","-abslog=$work/game.log",'-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ExecCmds=DisableAllScreenMessages,r.MotionBlurQuality 0,r.Streaming.PoolSize 3800,r.ScreenPercentage 100,r.VSync 0')
    & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @opts *> "$work/console.log"
    $code=$LASTEXITCODE
    Select-String -Path "$work/game.log" -Pattern 'PISTOL_FIELD|RIFLE_SPRINT_AUDIT|Fatal error:|Assertion failed:'|Select-Object -Last 15|ForEach-Object {$_.Line}
    exit $code
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
