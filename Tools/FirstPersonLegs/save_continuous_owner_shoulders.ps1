$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
$saved=Get-Content -LiteralPath (Join-Path $project 'SourceAssets/SleeveSpikeRepair20261006/saved_shoulders.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$catalog=Get-Content -LiteralPath (Join-Path $project 'Content/ColdSteelData/modular_outfits.json') -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($item in $saved.PSObject.Properties) {
    $shirt=$catalog.items.($item.Name)
    if ($shirt.rig_meshes.Jason -cne $item.Value.source -or $shirt.owner_body_meshes.Jason -cne $item.Value.mesh) {
        throw 'Historical shoulder save no longer owns these garments. Use publish_shared_body.py to export the current bindings.'
    }
}
& (Join-Path $queue 'Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot 'save_continuous_owner_shoulders.py') -Options @('-nullrhi')
