param(
    [string]$ArtRoot='F:/FPSGAMEData/ArtProduction',
    [string]$Python=(Join-Path $env:LOCALAPPDATA 'Programs/Python/Python311/python.exe')
)
# New leaf only, no writes to other UE packages. Copy dependencies before the mesh.
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$batch=Join-Path $ArtRoot 'EquipmentBlueprint/20261212-V1'
$hostReceipt=Join-Path $batch 'host.json'
$source=Join-Path $batch 'FolioHost/Content/Items/EquipmentBlueprint'
$target=Join-Path $root 'Content/Items/EquipmentBlueprint'
$files=@('T_EquipmentDraft_BC','T_EquipmentDraft_N','T_EquipmentDraft_ORM','T_EquipmentDraft_Cover',
    'M_EquipmentDraft_Plate','M_EquipmentDraft_Binding','SM_EquipmentBlueprint')
$receipt=Get-Content -LiteralPath $hostReceipt -Raw -Encoding utf8 | ConvertFrom-Json
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    foreach ($asset in $files) {
        if ("/Game/Items/EquipmentBlueprint/$asset.$asset" -notin $receipt.packages) {
            throw "Host did not produce $asset"
        }
        $output=Join-Path $target "$asset.uasset"
        if (Test-Path -LiteralPath $output) {
            throw "Existing destination is protected: $output"
        }
    }
    [IO.Directory]::CreateDirectory($target) | Out-Null
    foreach ($asset in $files) {
        foreach ($extension in @('.ubulk','.uexp','.uasset')) {
            $inputFile=Join-Path $source ($asset+$extension)
            if ($extension -eq '.uasset' -or (Test-Path -LiteralPath $inputFile)) {
                [IO.File]::Copy($inputFile,(Join-Path $target ($asset+$extension)),$false)
            }
        }
    }
    [IO.File]::Copy($hostReceipt,(Join-Path $batch 'import.json'),$false)
    Write-Output "Published new packages: $($files.Count) ($target)"
    & $Python (Join-Path $PSScriptRoot 'publish.py') $ArtRoot
    if ($LASTEXITCODE -ne 0) {throw 'Run publish.py after the item catalog conflict is resolved.'}
} finally {
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
