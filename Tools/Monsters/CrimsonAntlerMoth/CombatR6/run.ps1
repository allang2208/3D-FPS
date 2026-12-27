param([switch]$Audit,[switch]$UseIsolatedLink)
$ErrorActionPreference='Stop'
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../..'))
$work="$base/Work/MothCombatR6"
$batch='F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227'
$env:FPSGAME_MOTH_FLIGHT_BATCH=$batch
$env:MOTH_REVIEW_WORK=$work
$env:MOTH_REVIEW_SUB='1'
$script=if($Audit){'audit.py'}else{'install.py'}
if($Audit){
    # A read-only asset mount and copied binaries, independent of any loaded editor modules.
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
}
$cmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$env:TEMP="$work/Temp";$env:TMP=$env:TEMP
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
$user="$work/Import"
foreach($d in ($env:TEMP,"$user/Intermediate",$batch)){[void][IO.Directory]::CreateDirectory($d)}
if(!(Test-Path -LiteralPath "$user/Intermediate/CachedAssetRegistry") -and (Test-Path -LiteralPath "$base/Intermediate/CachedAssetRegistry")){
 Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistry" -Destination "$user/Intermediate" -Recurse
 Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination "$user/Intermediate"
}
$deadline=(Get-Date).AddMinutes(15)
while($true){
 $os=Get-CimInstance Win32_OperatingSystem
 if($os.FreeVirtualMemory -gt 11700000 -and $os.FreePhysicalMemory -gt 1580000){break}
 if((Get-Date) -gt $deadline){throw 'Editor import needs memory'}
 Start-Sleep -Seconds 6
}
foreach($p in Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"){
 if(!$p.CommandLine -or $p.CommandLine -match 'CrimsonAntlerMoth' -or ($p.Name -eq 'UnrealEditor.exe' -and $p.CommandLine.Replace('\','/').Contains("$base/FPSGAME.uproject"))){throw 'Asset in use'}
}
$log="$batch/$script-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
$us=@('-run=pythonscript',"-script=$PSScriptRoot/$script",'-nullrhi','-NoShaderCompile','-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile',
 '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash','-AssetGatherAll=false','-NoSaveConfig','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',
 "-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT","-UserDir=$user","-abslog=$log",'-stdout','-FullStdOutLogOutput')
Write-Output $log
& $cmd "$base/FPSGAME.uproject" @us |Where-Object {$_ -match 'MOTH_R6_|MOTH_POSE|MOTH-AUDIT.*(FAIL|FINAL_RESULT|PYTHON_RETURN)|LogPython: Error|Fatal error|LogWindows: Error|LogInit: Display: (Success|Failure)'}
exit $LASTEXITCODE
