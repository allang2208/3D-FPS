$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work = Join-Path $root 'Work/DualAkimboMW19_20261220'
$stage = 'F:/FPSGAMEData/ArtProduction/DualAkimboMW19_20261220/Stage'
$project = Join-Path $stage 'DualAkimboMW19Studio.uproject'
if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine -like '*DualAkimboMW19Studio.uproject*' }) {
    throw 'DualAkimboMW19 stage busy'
}
New-Item -ItemType Directory -Path "$stage/Config", "$stage/Content/Weapons", "$stage/Content/Characters" -Force | Out-Null
@{
    FileVersion = 3
    EngineAssociation = '5.8'
    Plugins = @(
        @{ Name = 'PythonScriptPlugin'; Enabled = $true },
        @{ Name = 'EditorScriptingUtilities'; Enabled = $true }
    )
} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $project -Encoding utf8

foreach ($folder in @(
    'Weapons/PistolFamily/R3',
    'Weapons/NightjarN9/R5',
    'Weapons/DesertEagle/R12',
    'Weapons/PitViper2011',
    'Weapons/G18',
    'Weapons/M4InfimaRigV4',
    'Weapons/TacticalDevices20260913',
    'Characters/ModularOutfit20260924'
)) {
    $to = "$stage/Content/$folder"
    New-Item -ItemType Directory -Path (Split-Path -Parent $to) -Force | Out-Null
    if (!(Test-Path -LiteralPath $to)) {
        New-Item -ItemType Junction -Path $to -Target "$root/Content/$folder" | Out-Null
    }
}

$script = Join-Path $PSScriptRoot 'import_ue.py'
$log = "$work/import.log"
$options = @(
    $project, '-unattended', '-nop4', '-nosound', '-nosplash', '-noautosave', '-NoLiveCoding',
    "-abslog=$log", '-Multiprocess', '-NoAssetRegistryCacheWrite', '-NoTurnkey', '-NoAutoSDK', '-NoCrashDialog',
    '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
    '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
    '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
    '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
    '-nullrhi', '-run=pythonscript', "-script=$script"
)
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/import_console.log"
$result = $LASTEXITCODE
Select-String -LiteralPath $log -Pattern 'LogPython: Error:|AKIMBO_SAVED' | Select-Object -Last 20 | ForEach-Object { $_.Line }
exit $result
