param(
    [switch]$InstallOnly,
    [switch]$Bows,
    [string]$ArtRoot='F:/FPSGAMEData/ArtProduction',
    [string]$UeCmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$Cache='F:/FPSGAMEData/Caches/DerivedDataCache'
)
# Only reprint the existing three page textures. This does not modify the 120-cell sheet or puzzle.
$ErrorActionPreference='Stop'
$series=if ($Bows) {'Bows'} else {'Snipers'}
$hostName=if ($Bows) {'BowCritFolioHost'} else {'SniperCritFolioHost'}
$version=if ($Bows) {'20261215-BowCrit'} else {'20261215-SniperCrit'}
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
    $liveReceipt=Join-Path $batch 'import.json'
    if ($InstallOnly -and (Test-Path -LiteralPath $liveReceipt)) {
        $installed=Get-Content -LiteralPath $liveReceipt -Encoding utf8 -Raw | ConvertFrom-Json
        if ($installed.saved.Count -eq 3) {
            Write-Output 'All three packages were saved in the active editor.'
            return
        }
    }
    if (!$InstallOnly) {
        $env:FPS_FOLIO_ART_ROOT=$ArtRoot
        $task=Join-Path $PSScriptRoot '../Rifles/import_ue.py'
        $params=@($projectFile,'-run=pythonscript',"-script=$task",'-unattended','-nullrhi','-nosplash',
            '-NoLiveCoding','-nosound','-nop4','-Multiprocess','-AssetGatherAll=false','-NoAssetRegistryCacheWrite',
            '-corelimit=4',"-LocalDataCachePath=$Cache","-ZenDataPath=$Cache/Zen",
            "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Cache/VT","-abslog=$log")
        & $UeCmd @params *> "$log.stdout.txt"
        $exitCode=$LASTEXITCODE
        Write-Output "$series folio import: $exitCode $log"
        Select-String -LiteralPath $log -Pattern 'RIFLE_FOLIO_|LogPython: Error|Error:' | Select-Object -Last 24 | ForEach-Object Line
        if ($exitCode -ne 0) { throw "$hostName exited with $exitCode" }

    }
    $saved=Get-Content -LiteralPath (Join-Path $batch 'host.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $start=Join-Path $ArtRoot "EquipmentBlueprint/20261215-Snipers/SniperFolioHost/Content/$mount"
    $names=@('T_Workshop_ue_svd','T_Workshop_ue_svch','T_Workshop_ue_m24')
    if ($Bows) {
        $start=Join-Path $ArtRoot "EquipmentBlueprint/20261215-Bows/BowFolioHost/Content/$mount"
        $names=@('T_Workshop_bow_dark','T_Workshop_bow_woodsteel','T_Workshop_bow_frontier_compound')
    }
    $backup=Join-Path $batch 'PreviousContent'
    [IO.Directory]::CreateDirectory($backup) | Out-Null
    $todo=@()
    foreach ($name in $names) {
        if ("/Game/$mount/$name.$name" -notin $saved.packages) {throw "Missing host page: $name"}
        $oldFile=Join-Path $start "$name.uasset"
        $newFile=Join-Path $hostMount "$name.uasset"
        $dst=Join-Path $target "$name.uasset"
        foreach ($dir in @($target,$hostMount)) {
            foreach ($ext in @('.ubulk','.uexp')) {
                if (Test-Path -LiteralPath (Join-Path $dir ($name+$ext))) {throw "Unexpected payload: $name"}
            }
        }
        $current=(Get-FileHash -LiteralPath $dst).Hash
        if ($current -eq (Get-FileHash -LiteralPath $newFile).Hash) {continue}
        if ($current -ne (Get-FileHash -LiteralPath $oldFile).Hash) {throw "Concurrent page edit, preserved $name"}
        $todo+=@{Dst=$dst;New=$newFile;Name=$name;Hash=$current}
    }
    if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine -match 'FPSGAME.uproject'}) {
        throw 'FPSGAME is active. Pages staged only.'
    }
    foreach ($job in $todo) {
        $tmp=Join-Path $target ($job.Name+'.'+[guid]::NewGuid().ToString('N')+'.tmp')
        $old=Join-Path $backup ($job.Name+'.uasset')
        if(Test-Path -LiteralPath $old){throw "Existing recovery asset protected: $old"}
        [IO.File]::Copy($job.New,$tmp,$false)
        if ((Get-FileHash -LiteralPath $job.Dst).Hash -ne $job.Hash) {throw "Active edit: $($job.Name)"}
        [IO.File]::Replace($tmp,$job.Dst,$old)
        Write-Output "INSTALLED $($job.Name)"
    }
    [IO.File]::Copy((Join-Path $batch 'host.json'),(Join-Path $batch 'import.json'),$true)
} finally {
    $env:FPS_FOLIO_ART_ROOT=$oldRoot
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
