param([string]$Mode = "all")
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work = Join-Path $root 'Work/PistolFixes_20261225'
$archive = 'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolFixes_20261225'
$backupRoot = Join-Path $archive 'Before/Content'
$stage = 'F:/FPSGAMEData/ArtProduction/PistolFixes_20261225/Stage'
$project = Join-Path $stage 'PistolFixesStudio.uproject'

if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine -like '*PistolFixesStudio.uproject*' }) {
    throw 'PistolFixesStudio stage busy'
}

# 1. Backup ALL target .uassets BEFORE overwriting (only once so original pre-fix state is never clobbered!)
function Backup-Rel($relPath) {
    $src = Join-Path "$root/Content" $relPath
    $dst = Join-Path $backupRoot $relPath
    if ((Test-Path -LiteralPath $src) -and !(Test-Path -LiteralPath $dst)) {
        New-Item -ItemType Directory -Path (Split-Path -Parent $dst) -Force | Out-Null
        Copy-Item -LiteralPath $src -Destination $dst -Force
    }
}

if ($Mode -in @('all', 'backup', 'import')) {
    Write-Host "Backing up pre-fix .uassets to $backupRoot ..."
    # G18 Single & Left animations
    foreach ($side in @('Single', 'Left')) {
        Get-ChildItem "$root/Content/Weapons/G18/X13_R2_20261218/$side/Animations" -Filter 'A_G18_*.uasset' | ForEach-Object {
            Backup-Rel "Weapons/G18/X13_R2_20261218/$side/Animations/$($_.Name)"
        }
    }
    # Pit Viper SK + Skeleton + Single/Left inspect
    Backup-Rel "Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny.uasset"
    Backup-Rel "Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny_Skeleton.uasset"
    Backup-Rel "Weapons/PistolFamily/R3/PitViper2011/Single/Animations/A_PitViper2011_inspect.uasset"
    Backup-Rel "Weapons/PistolFamily/R3/PitViper2011/Left/Animations/A_PitViper2011_inspect.uasset"
    # Dual Semi-Auto QuickCombat (96)
    foreach ($tag in @('M1911', 'PitViper2011', 'DesertEagle', 'G18')) {
        foreach ($side in @('r', 'l')) {
            Get-ChildItem "$root/Content/Weapons/DualAkimboMW19_20261220/$tag/$side/Animations" -Filter '*quickcombat*.uasset' | ForEach-Object {
                Backup-Rel "Weapons/DualAkimboMW19_20261220/$tag/$side/Animations/$($_.Name)"
            }
        }
    }
    # Dual Revolver QuickCombat (24)
    foreach ($tag in @('DW715', 'RSH12')) {
        foreach ($side in @('r', 'l')) {
            Get-ChildItem "$root/Content/Weapons/DualRevolversMW19_20261220/$tag/$side/Animations" -Filter '*quickcombat*.uasset' | ForEach-Object {
                Backup-Rel "Weapons/DualRevolversMW19_20261220/$tag/$side/Animations/$($_.Name)"
            }
        }
    }
    $bakCount = (Get-ChildItem $backupRoot -Recurse -File).Count
    Write-Host "Backup verified: $bakCount pre-fix .uasset files secured under $backupRoot"
}

# 2. Set up isolated staging host on F drive
New-Item -ItemType Directory -Path "$stage/Config", "$stage/Content/Weapons", "$stage/Content/Characters" -Force | Out-Null
@{
    FileVersion = 3
    EngineAssociation = '5.8'
    Plugins = @(
        @{ Name = 'PythonScriptPlugin'; Enabled = $true },
        @{ Name = 'EditorScriptingUtilities'; Enabled = $true },
        @{ Name = 'SkeletalMeshModelingTools'; Enabled = $true }
    )
} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $project -Encoding utf8

foreach ($folder in @(
    'Weapons/G18',
    'Weapons/PitViper2011',
    'Weapons/PistolFamily/R3',
    'Weapons/DualAkimboMW19_20261220',
    'Weapons/DualRevolversMW19_20261220',
    'Weapons/DanWesson715',
    'Weapons/PistolDualWield20260914',
    'Weapons/RSH12',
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

function Invoke-StagePy($scriptName, $pattern) {
    $script = Join-Path $PSScriptRoot "$scriptName.py"
    $log = "$work/${scriptName}.log"
    $options = @(
        $project, '-unattended', '-nop4', '-nosound', '-nosplash', '-noautosave', '-NoLiveCoding',
        "-abslog=$log", '-Multiprocess', '-NoAssetRegistryCacheWrite', '-NoTurnkey', '-NoAutoSDK', '-NoCrashDialog',
        '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
        '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
        '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
        '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
        '-nullrhi', '-run=pythonscript', "-script=$script"
    )
    & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/${scriptName}_console.log"
    $rc = $LASTEXITCODE
    Select-String -LiteralPath $log -Pattern $pattern | Select-Object -Last 30 | ForEach-Object { $_.Line }
    if ($rc -ne 0) { throw "UE commandlet $scriptName failed with exit code $rc (see $log)" }
}

if ($Mode -in @('all', 'import')) {
    Invoke-StagePy 'import_ue' 'LogPython: Error:|G18_SAVED|VIPER_|DUAL_|PISTOL_FIXES_IMPORT_SUCCESS'
}
if ($Mode -in @('all', 'verify')) {
    Invoke-StagePy 'verify_ue' 'LogPython: Error:|VERIFY_FAIL|PISTOL_FIXES_VERIFY|ISSUE:'
}
