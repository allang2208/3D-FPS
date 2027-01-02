# No-argument call is offline and never installs a package or switches a map.
param([string]$ScriptName = '')
$ErrorActionPreference = 'Stop'
$source = (Get-Item -LiteralPath $PSScriptRoot).Parent
$project = $source.Parent.FullName
if (-not $ScriptName) {
    $compiler = Join-Path $source.FullName 'ProductionMasters_20261228/DungeonSources/DS-LIVING-R01/rebuild.py'
    & python.exe -I -B -X utf8 $compiler
    if ($LASTEXITCODE -ne 0) { throw "Offline generation failed ($LASTEXITCODE)." }
    return
}
$entry = $ScriptName.Replace('\', '/')
$allowed = @('Scripts/import_quixel.py','Scripts/dump_rooms.py','Scripts/build_living.py','Scripts/living_assets_batch.py')
if ($entry -notin $allowed) { throw "Inactive or unsupported facility task: $entry" }
$path = Get-Item -LiteralPath (Join-Path $PSScriptRoot $entry)
if ($path.Attributes -band [IO.FileAttributes]::ReparsePoint -or
    $path.Directory.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Redirected script path.' }
& (Join-Path $project 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath $path.FullName -Options @('-NullRHI')
if ($LASTEXITCODE -ne 0) { throw "Queued asset task failed ($LASTEXITCODE)." }
