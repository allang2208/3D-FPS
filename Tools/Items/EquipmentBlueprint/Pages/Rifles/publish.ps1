param(
    [switch]$MachineGuns,
    [switch]$Shotguns,
    [switch]$Pistols,
    [switch]$Bows,
    [switch]$TwoHanded,
    [switch]$OneHanded,
    [switch]$Shields,
    [switch]$Staffs,
    [switch]$Tactical,
    [switch]$Magic,
    [switch]$Heavy,
    [switch]$Marksman,
    [switch]$Work,
    [switch]$Backpacks,
    [switch]$StageNoWood,
    [string]$ArtRoot='F:/FPSGAMEData/ArtProduction',
    [string]$UeCmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$Cache='F:/FPSGAMEData/Caches/DerivedDataCache'
)
# New texture packages only, independent of the active project and its editor.
$ErrorActionPreference='Stop'
if ($Shotguns -and ($MachineGuns -or $StageNoWood)) {throw 'Select a single publication batch.'}
if ($Pistols -and ($Shotguns -or $MachineGuns -or $StageNoWood)) {throw 'Select a single publication batch.'}
if ($Bows -and ($Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood)) {throw 'Select a single publication batch.'}
if ($TwoHanded -and ($Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood)) {throw 'Select one edition.'}
if ($OneHanded -and ($TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood)) {throw 'Select one edition.'}
if ($Shields -and ($OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood)) {throw 'Select one edition.'}
if ($Staffs -and ($Shields -or $OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood)) {throw 'Select one edition.'}
$series=if ($Staffs) {'Staffs'} elseif ($Shields) {'Shields'} elseif ($OneHanded) {'OneHanded'} elseif ($TwoHanded) {'TwoHanded'} elseif ($Bows) {'Bows'} elseif ($Pistols) {'Pistols'} elseif ($Shotguns) {'Shotguns'} elseif ($MachineGuns) {'MachineGuns'} else {'Rifles'}
$hostName=if ($Staffs) {'StaffFolioHost'} elseif ($Shields) {'ShieldFolioHost'} elseif ($OneHanded) {'OneHandedFolioHost'} elseif ($TwoHanded) {'TwoHandedFolioHost'} elseif ($Bows) {'BowFolioHost'} elseif ($Pistols) {'PistolFolioHost'} elseif ($Shotguns) {'ShotgunFolioHost'} elseif ($MachineGuns) {'MachineGunFolioHost'} else {'RifleFolioHost'}
$version="20261215-$series"
if ($Tactical) {
    if ($Staffs -or $Shields -or $OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood) {throw 'Select one edition.'}
    $series='Tactical'
    $hostName='TacticalFolioHost'
    $version='20261216-Tactical'
}
if ($Magic) {
    if ($Tactical -or $Staffs -or $Shields -or $OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood) {throw 'Select one edition.'}
    $series='Magic'
    $hostName='MagicFolioHost'
    $version='20261216-Magic'
}
if ($Heavy) {
    if ($Magic -or $Tactical -or $Staffs -or $Shields -or $OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood) {throw 'Select one edition.'}
    $series='Heavy'
    $hostName='HeavyFolioHost'
    $version='20261216-Heavy'
}
if ($Marksman) {
    if ($Heavy -or $Magic -or $Tactical -or $Staffs -or $Shields -or $OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood) {throw 'Select one edition.'}
    $series='Marksman'
    $hostName='MarksmanFolioHost'
    $version='20261216-Marksman'
}
if ($Work) {
    if ($Marksman -or $Heavy -or $Magic -or $Tactical -or $Staffs -or $Shields -or $OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood) {throw 'Select one edition.'}
    $series='Work'
    $hostName='WorkFolioHost'
    $version='20261216-Work'
}
if ($Backpacks) {
    if ($Work -or $Marksman -or $Heavy -or $Magic -or $Tactical -or $Staffs -or $Shields -or $OneHanded -or $TwoHanded -or $Bows -or $Pistols -or $Shotguns -or $MachineGuns -or $StageNoWood) {throw 'Select one edition.'}
    $series='Backpacks'
    $hostName='BackpacksFolioHost'
    $version='20261216-Backpacks'
}
if ($StageNoWood) {
    $version+='-NoWood'
    $hostName+='NoWood'
}
$batch=Join-Path $ArtRoot "EquipmentBlueprint/$version"
$hostDir=Join-Path $batch $hostName
$projectFile=Join-Path $hostDir "$hostName.uproject"
$log=Join-Path $batch ('stage-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
[IO.Directory]::CreateDirectory((Join-Path $hostDir 'Content')) | Out-Null
[IO.Directory]::CreateDirectory((Join-Path $hostDir 'Config')) | Out-Null
if (!(Test-Path -LiteralPath $projectFile)) {
    [ordered]@{FileVersion=3;EngineAssociation='5.8';Plugins=@(
        @{Name='EditorScriptingUtilities';Enabled=$true},
        @{Name='PythonScriptPlugin';Enabled=$true}
    )} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $projectFile -Encoding utf8
}
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../../..')).Path
$live=Join-Path $root 'Content'
$mount="Items/EquipmentBlueprint/Pages/$series"
$hostMount=Join-Path $hostDir "Content/$mount"
$target=Join-Path $live $mount
$plates=Get-Content -LiteralPath (Join-Path $ArtRoot "SourceAssets/Items/EquipmentBlueprint/$version/plates.json") -Encoding utf8 -Raw | ConvertFrom-Json
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
$oldRoot=$env:FPS_FOLIO_ART_ROOT
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    foreach ($entry in $plates) {
        $allowed=if ($Bows) {'^T_Workshop_bow_(dark|woodsteel|frontier_compound)$'} else {'^T_Workshop_ue_[a-z0-9_]+$'}
        if ($TwoHanded) {$allowed='^T_Workshop_(ue_[a-z0-9_]+|TwoHandedIcons)$'}
        if ($OneHanded) {$allowed='^T_Workshop_(ue_kukri|ue_tactical_hatchet|ue_crystal_dagger|OneHandedIcons)$'}
        if ($Staffs) {$allowed='^T_Workshop_ue_apprentice_staff$'}
        if ($Tactical) {$allowed='^T_Workshop_(ue_[a-z0-9_]+|set_(st6|modern|heavy)_tactical)$'}
        if ($Magic) {$allowed='^T_Workshop_(ue_((archmage|blue_mage|observatory_scholar)_(hat|robe|pants|gloves|boots)|arcane_conduit_belt)|set_(blue_mage|observatory_scholar|archmage))$'}
        if ($Heavy) {$allowed='^T_Workshop_(ue_((knight_plate|arcane_templar)_(helmet|cuirass|legs|gauntlets|boots)|chainmail_(shirt|pants)|steel_(armet|gauntlets)|armored_boots|melee_combat_belt)|set_(steel_chainmail|knight_plate|arcane_templar))$'}
        if ($Marksman) {$allowed='^T_Workshop_(ue_(ranger_feather_hat|field_sweater|field_gloves|leather_(pants|boots)|bandit_(mask|tunic|pants|gloves|boots))|set_(ranger_field|bandit_marksman))$'}
        if ($Work) {$allowed='^T_Workshop_(ue_(field_hat|work_jacket|cargo_pants|original_gloves|boots)|set_workwear)$'}
        if ($Backpacks) {$allowed='^T_Workshop_ue_(simple_sling_bag|(portable|mountain|expedition|pathfinder|farreach|special_duty)_backpack)$'}
        if ($Shields) {$allowed='^T_Workshop_ue_wooden_buckler$'}
        if ($entry.name -notmatch $allowed) {throw 'Invalid page key'}
        if (!$StageNoWood -and (Test-Path -LiteralPath (Join-Path $target ($entry.name+'.uasset')))) {throw 'First publication only. Existing art protected.'}
    }
    $env:FPS_FOLIO_ART_ROOT=$ArtRoot
    $task=Join-Path $PSScriptRoot 'import_ue.py'
    $params=@($projectFile,'-run=pythonscript',"-script=$task",'-unattended','-nullrhi','-nosplash',
        '-NoLiveCoding','-nosound','-nop4','-Multiprocess','-AssetGatherAll=false','-NoAssetRegistryCacheWrite',
        '-corelimit=4',"-LocalDataCachePath=$Cache","-ZenDataPath=$Cache/Zen",
        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Cache/VT","-abslog=$log")
    if ($Marksman -or $Work -or $Backpacks) { $params+=@('-NoTurnkey','-NoAutoSDK') }
    & $UeCmd @params *> "$log.stdout.txt"
    $exitCode=$LASTEXITCODE
    Write-Output "$series folio import: $exitCode $log"
    Select-String -LiteralPath $log -Pattern 'RIFLE_FOLIO_|LogPython: Error|Error:' | Select-Object -Last 24 | ForEach-Object Line
    if ($exitCode -ne 0) { throw "$hostName exited with $exitCode" }
    $receipt=Join-Path $batch 'host.json'
    $saved=Get-Content -LiteralPath $receipt -Raw -Encoding utf8 | ConvertFrom-Json
    foreach ($entry in $plates) {
        $name=$entry.name
        if ("/Game/$mount/$name.$name" -notin $saved.packages) {throw "Not saved: $name"}
    }
    if ($StageNoWood) {
        Write-Output "Staged $($saved.packages.Count) pages under $hostMount. No live packages written."
        return
    }
    [IO.Directory]::CreateDirectory($target) | Out-Null
    foreach ($entry in $plates) {
        foreach ($extension in @('.ubulk','.uexp','.uasset')) {
            $file=$entry.name+$extension
            $from=Join-Path $hostMount $file
            if ($extension -eq '.uasset' -or (Test-Path -LiteralPath $from)) {
                [IO.File]::Copy($from,(Join-Path $target $file),$false)
            }
        }
    }
    [IO.File]::Copy($receipt,(Join-Path $batch 'import.json'),$false)
    Write-Output "Published $($saved.packages.Count) $series folio sheets to $mount"
} finally {
    $env:FPS_FOLIO_ART_ROOT=$oldRoot
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
