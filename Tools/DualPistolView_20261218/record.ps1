param([Parameter(Mandatory=$true)][ValidateSet('V5','R3')][string]$Take,[string]$Run='First',[int]$Fps=30)
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Invalid output folder'}
$project=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$batch=Join-Path $project 'Work/DualPistolView_20261218'
$work=Join-Path $batch "$Run/$Take"
$root='F:/FPSGAMEData/ArtProduction/DualPistolView_20261218/Game'
$dest="F:/FPSGAMEData/ArtReviews/DualPistolView_20261218/$Run/$Take"
$Map='/Game/Weapons/M4InfimaRigV4/Preview/L_M4RigValidation'
$Pairs='ue_m1911+ue_m1911'
if(Test-Path "$dest/$Pairs"){throw 'Choose a new take directory'}
$profile='RifleSprintAudit-PV'+[guid]::NewGuid().ToString('N').Substring(0,10)
$user=Join-Path $work $profile
New-Item -ItemType Directory -Path $user,$dest,"$root/Config","$root/Binaries/Win64","$root/Plugins" -Force |Out-Null
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(5))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'Bridge busy'}
    $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine -like "*DualPistolView_20261218*Game*FPSGAME.uproject*"}
    if($busy){throw 'Capture host already active'}
    # The capture uses an independent project, executable modules, shader config,
    # logs, user directory and save profile. Content is only read by the game.
    Copy-Item -LiteralPath "$project/FPSGAME.uproject" -Destination "$root/FPSGAME.uproject"
    Get-ChildItem "$project/Config" -File | Copy-Item -Destination "$root/Config"
    Get-ChildItem "$project/Binaries/Win64" -File | Where-Object {($_.Extension -in '.dll','.modules') -and $_.Name -ne 'UnrealEditor-FPSGAME.dll'} | Copy-Item -Destination "$root/Binaries/Win64"
    Copy-Item -LiteralPath "$batch/Native/UnrealEditor-FPSGAME.dll" -Destination "$root/Binaries/Win64/UnrealEditor-FPSGAME.dll"
    foreach($name in 'Content','Shaders'){
        $dir="$project/$name"
        if((Test-Path -LiteralPath $dir) -and !(Test-Path -LiteralPath "$root/$name")){New-Item -ItemType Junction -Path "$root/$name" -Target $dir|Out-Null}
    }
    foreach($plugin in Get-ChildItem -LiteralPath "$project/Plugins" -Directory){
        $to="$root/Plugins/$($plugin.Name)"
        New-Item -ItemType Directory -Path "$to/Binaries/Win64" -Force|Out-Null
        Get-ChildItem -LiteralPath $plugin.FullName -File -Filter '*.uplugin' | Copy-Item -Destination $to
        $bin=Join-Path $plugin.FullName 'Binaries/Win64'
        if(Test-Path -LiteralPath $bin){
            Get-ChildItem -LiteralPath $bin -File|Where-Object {$_.Extension -in '.dll','.modules'}|Copy-Item -Destination "$to/Binaries/Win64"
        }
        foreach($name in 'Config','Content','Shaders','Resources'){
            $dir=Join-Path $plugin.FullName $name
            if((Test-Path -LiteralPath $dir) -and !(Test-Path -LiteralPath "$to/$name")){New-Item -ItemType Junction -Path "$to/$name" -Target $dir|Out-Null}
        }
    }
    $opts=@("$root/FPSGAME.uproject",$Map,'-game','-DualSprintStudy','-AssetGatherAll=false','-RenderOffscreen','-unattended','-windowed','-ResX=1024','-ResY=576','-ForceRes','-d3d12','-nop4','-nosplash','-nosound','-NoLiveCoding','-Multiprocess','-UseFixedTimeStep',"-FPS=$Fps",'-FixedSeed','-SkipStartupMenu','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-GunplayAudit','-RifleSprintAudit','-PistolFieldCapture',"-FieldPairs=$Pairs","-FieldPath=$dest","-ColdSteelProfile=$profile","-UserDir=$user","-abslog=$work/game.log",'-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ExecCmds=DisableAllScreenMessages,r.MotionBlurQuality 0,r.Streaming.PoolSize 3800,r.ScreenPercentage 100,r.VSync 0')
    if($Take -eq 'V5'){$opts+='-DualSprintV5Take'}
    & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @opts *> "$work/console.log"
    $code=$LASTEXITCODE
    Select-String -Path "$work/game.log" -Pattern 'PISTOL_FIELD|RIFLE_SPRINT_AUDIT|Fatal error:|Assertion failed:'|Select-Object -Last 15|ForEach-Object {$_.Line}
    exit $code
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
