param(
    [string]$ArtRoot='F:/FPSGAMEData/ArtProduction',
    [string]$UeCmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',
    [string]$Cache='F:/FPSGAMEData/Caches/DerivedDataCache'
)
# Isolated case, only the two materials and their dependencies are copied in.
$ErrorActionPreference='Stop'
$batch=Join-Path $ArtRoot 'EquipmentBlueprint/20261212-OpenCase'
$hostDir=Join-Path $batch 'CaseHost'
$projectFile=Join-Path $hostDir 'CaseHost.uproject'
$log=Join-Path $batch ('stage-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
[IO.Directory]::CreateDirectory((Join-Path $hostDir 'Content')) | Out-Null
[IO.Directory]::CreateDirectory((Join-Path $hostDir 'Config')) | Out-Null
if (!(Test-Path -LiteralPath $projectFile)) {
    [ordered]@{FileVersion=3;EngineAssociation='5.8';Plugins=@(
        @{Name='EditorScriptingUtilities';Enabled=$true},
        @{Name='PythonScriptPlugin';Enabled=$true}
    )} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $projectFile -Encoding utf8
}
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$live=Join-Path $root 'Content'
$caseContent=Join-Path $hostDir 'Content'
$folio='Items/EquipmentBlueprint'
$cook='Building/CookingManual20261208'
$dependencies=@(
    "$folio/M_EquipmentDraft_Binding",
    "$folio/T_EquipmentDraft_BC",
    "$folio/T_EquipmentDraft_N",
    "$folio/T_EquipmentDraft_ORM",
    "$cook/Materials/M_CookingManual_PageEdges",
    "$cook/Textures/T_CookingManual_PageEdges_BC",
    "$cook/Textures/T_CookingManual_PageEdges_N"
)
$open="$folio/Reader/SM_EquipmentDraft_Open"
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
$oldRoot=$env:FPS_FOLIO_ART_ROOT
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    if (Test-Path -LiteralPath (Join-Path $live "$open.uasset")) {throw 'Open case already exists. First publication only.'}
    foreach ($path in $dependencies) {
        $destination=Join-Path $caseContent $path
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($destination)) | Out-Null
        foreach ($extension in @('.ubulk','.uexp','.uasset')) {
            $original=Join-Path $live ($path+$extension)
            if ($extension -eq '.uasset' -or (Test-Path -LiteralPath $original)) {
                [IO.File]::Copy($original,($destination+$extension),$true)
            }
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
    Write-Output "Isolated case import: $exitCode $log"
    Select-String -LiteralPath $log -Pattern 'OPEN_CASE_|LogPython: Error|Error:' | Select-Object -Last 24 | ForEach-Object Line
    if ($exitCode -ne 0) { throw "CaseHost exited with $exitCode" }
    $receipt=Join-Path $batch 'host.json'
    $saved=Get-Content -LiteralPath $receipt -Raw -Encoding utf8 | ConvertFrom-Json
    if ($saved.package -ne "/Game/$open.SM_EquipmentDraft_Open") {throw 'Unexpected host output'}
    $publish=Join-Path $live $open
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($publish)) | Out-Null
    foreach ($extension in @('.ubulk','.uexp','.uasset')) {
        $file=Join-Path $caseContent ($open+$extension)
        if ($extension -eq '.uasset' -or (Test-Path -LiteralPath $file)) {
            [IO.File]::Copy($file,($publish+$extension),$false)
        }
    }
    [IO.File]::Copy($receipt,(Join-Path $batch 'import.json'),$false)
    Write-Output "Published $($saved.package)"
} finally {
    $env:FPS_FOLIO_ART_ROOT=$oldRoot
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
