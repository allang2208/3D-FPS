param(
    [string]$ArtRoot='F:/FPSGAMEData/ArtProduction',
    [string]$UeCmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$Cache='F:/FPSGAMEData/Caches/DerivedDataCache'
)
# First publication to an unused directory. Keep all dependencies local to the Snipers folder.
$ErrorActionPreference='Stop'
$series='Snipers'
$hostName='SniperFolioHost'
$version="20261215-Snipers"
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
    $names=@($plates | ForEach-Object {$_.name}) + @('T_Workshop_Equipment120','T_ProofMat','M_ProofPaper','M_ProofInk','M_ProofGilt','SM_ProofFrame') + @(1..5 | ForEach-Object {"SM_ProofTile$_"})
    foreach ($name in $names) {
        if ($name -notmatch '^(SM_Proof|T_Workshop_|T_Proof|M_Proof)[a-zA-Z0-9_]+$') {throw 'Invalid asset name'}
        foreach ($extension in @('.uasset','.uexp','.ubulk')) {
            if (Test-Path -LiteralPath (Join-Path $target ($name+$extension))) {throw "Existing package protected: $name"}
        }
    }
    $env:FPS_FOLIO_ART_ROOT=$ArtRoot
    $task=Join-Path $PSScriptRoot 'import_ue.py'
    $params=@($projectFile,'-run=pythonscript',"-script=$task",'-unattended','-nullrhi','-nosplash',
        '-NoLiveCoding','-nosound','-nop4','-Multiprocess','-AssetGatherAll=false','-NoAssetRegistryCacheWrite',
        '-corelimit=4',"-LocalDataCachePath=$Cache","-ZenDataPath=$Cache/Zen",
        "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Cache/VT","-abslog=$log")
    & $UeCmd @params *> "$log.stdout.txt"
    $exitCode=$LASTEXITCODE
    Write-Output "$series folio import: $exitCode $log"
    Select-String -LiteralPath $log -Pattern 'SNIPER_FOLIO_|LogPython: Error|Error:' | Select-Object -Last 24 | ForEach-Object Line
    if ($exitCode -ne 0) { throw "$hostName exited with $exitCode" }
    $receipt=Join-Path $batch 'host.json'
    $saved=Get-Content -LiteralPath $receipt -Raw -Encoding utf8 | ConvertFrom-Json
    foreach ($name in $names) {
        if ("/Game/$mount/$name.$name" -notin $saved.packages) {throw "Not saved: $name"}
    }
    [IO.Directory]::CreateDirectory($target) | Out-Null
    foreach ($name in $names) {
        foreach ($extension in @('.ubulk','.uexp','.uasset')) {
            $file=$name+$extension
            $from=Join-Path $hostMount $file
            if ($extension -eq '.uasset' -or (Test-Path -LiteralPath $from)) {
                [IO.File]::Copy($from,(Join-Path $target $file),$false)
            }
        }
    }
    [IO.File]::Copy($receipt,(Join-Path $batch 'import.json'),$false)
    Write-Output "Published $($saved.packages.Count) $series packages to $mount"
} finally {
    $env:FPS_FOLIO_ART_ROOT=$oldRoot
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
