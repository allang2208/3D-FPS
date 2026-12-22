param([string]$ScriptName = 'extract_live_meshes.py')
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work = Join-Path $root 'Work/DualRevolversMW19_20261220'
New-Item -ItemType Directory -Path $work -Force | Out-Null
$stage = 'F:/FPSGAMEData/ArtProduction/DualRevolversMW19_20261220/Stage'
$project = Join-Path $stage 'DualRevolversMW19Studio.uproject'
if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine -like '*DualRevolversMW19Studio.uproject*' }) {
    throw 'DualRevolversMW19 stage busy'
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
    'Weapons/PistolDualWield20260914',
    'Weapons/DanWesson715',
    'Weapons/RSH12',
    'Weapons/M4InfimaRigV4',
    'Characters/ModularOutfit20260924'
)) {
    $to = "$stage/Content/$folder"
    New-Item -ItemType Directory -Path (Split-Path -Parent $to) -Force | Out-Null
    if (!(Test-Path -LiteralPath $to)) {
        New-Item -ItemType Junction -Path $to -Target "$root/Content/$folder" | Out-Null
    }
}

$script = Join-Path $PSScriptRoot $ScriptName
$log = "$work/$($ScriptName -replace '\.py$','').log"
$options = @(
    $project, '-unattended', '-nop4', '-nosound', '-nosplash', '-noautosave', '-NoLiveCoding',
    "-abslog=$log", '-Multiprocess', '-NoAssetRegistryCacheWrite', '-NoTurnkey', '-NoAutoSDK', '-NoCrashDialog',
    '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
    '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
    '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
    '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
    '-nullrhi', '-run=pythonscript', "-script=$script"
)
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/studio_console.log"
$result = $LASTEXITCODE
Select-String -LiteralPath $log -Pattern 'LogPython: Error:|EXPORT_LIVE|REVOLVER_SAVED|REVOLVER_VERIFY_RESULT' | Select-Object -Last 25 | ForEach-Object { $_.Line }
exit $result
