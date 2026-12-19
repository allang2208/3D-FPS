param([switch]$Fitted)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$mode=if ($Fitted){'Fitted'}else{'Standard'}
$work=Join-Path $root "Work/SinglePistolFit_20261218/Inventory$mode"
New-Item -ItemType Directory -Path $work -Force | Out-Null
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(5))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'Bridge busy'}
    $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {!$_.CommandLine -or $_.CommandLine -match 'FPSGAME\.uproject|\sFPSGAME(\s|$)'}
    if($busy){throw 'Project active'}
    $opts=@("$root/FPSGAME.uproject",'-run=ColdSteelWeaponIconCatalog',"-OutputDirectory=$work",'-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-RenderOffscreen','-AllowCommandletRendering','-d3d12','-NoTextureStreaming','-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoLiveCoding','-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog',"-abslog=$work/icon.log")
    if($Fitted){$opts+=@('-Definition=ue_m1911','-Parts=magazine=ext_mag,muzzle=multi_caliber_suppressor,reargrip=pistol_grip_diamond,tactical=blessed_laser,trigger=legendary_full_auto_trigger')}
    else{$opts+='-Definitions=ue_m1911,ue_pit_viper2011'}
    & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @opts *> "$work/console.log"
    $code=$LASTEXITCODE
    Select-String -Path "$work/icon.log" -Pattern 'WeaponIcon: prepare|WeaponIconCatalog: COMPLETE|WeaponIcon: ready|Fatal error:' |Select-Object -Last 9 | ForEach-Object {$_.Line}
    exit $code
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
