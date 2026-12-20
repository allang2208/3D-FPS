param([string]$Batch='Day',[int]$Seed=73109,[string]$Hour='12.65')
$ErrorActionPreference='Stop'
$h="$env:CR_WORK/Review"
$r="F:/FPSGAMEData/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Bench_R3/$Batch"
$u='E:/Program Files (x86)/UE_5.8/Engine'
New-Item -ItemType Directory -Path $r|Out-Null
$user="$h/Profile_$Batch"
New-Item -ItemType Directory -Path "$user/Intermediate"|Out-Null
foreach ($n in 'CachedAssetRegistry','CachedAssetRegistryDiscovery.bin'){
    $cache="$h/Final/Intermediate/$n"
    if(Test-Path $cache){Copy-Item -LiteralPath $cache -Destination "$user/Intermediate/$n" -Recurse}
}
$arg=@("$h/Final/FPSGAME.uproject",'/Game/GameMaps/Design/L_HedgeMaze_Subject','-game','-RenderOffscreen','-d3d12','-sm6','-ClearwaterNoMenu','-SkipStartupMenu','-CWReview',"-WallSeed=$Seed","-UserDir=$user/","-ColdSteelProfile=T8Review$Batch","-CourtOutput=$r","-CourtHour=$Hour",'-ResX=1920','-ResY=1080','-ForceRes','-windowed','-unattended','-NoSplash','-NoSound','-NoSteam','-NoP4','-NoScreenMessages','-NoVSync','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',"-abslog=$h/$Batch.log",'-NoAutoSDK','-NoTurnkey','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback','-Multiprocess','-NoAssetRegistryCacheWrite','-NoCrashDialog','-NoLiveCoding','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False')
$p=Start-Process -FilePath "$u/Binaries/Win64/UnrealEditor-Cmd.exe" -ArgumentList $arg -WindowStyle Hidden -PassThru -WorkingDirectory "$h/Final"
$p.Id|Set-Content "$h/$Batch.pid"
$p.WaitForExit()
Get-Content "$r/run.txt" -Tail 5
exit $p.ExitCode
