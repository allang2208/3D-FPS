# Create one independent candidate group through the existing queue.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$HostDirectory,
    [string]$Python="$env:USERPROFILE/AppData/Local/Programs/Python/Python311/python.exe"
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($HostDirectory)
& $Python -I -B -X utf8 (Join-Path $PSScriptRoot 'prepare_host.py') $target
if ($LASTEXITCODE) { throw 'No UE launch. Check the input edition and destination.' }
$entry=Join-Path $project 'Tools/AssetPipeline/import_enhancement_materials.py'
& (Join-Path $project 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath $entry -ProjectFile (Join-Path $target 'StoneDust.uproject') -Options @('-NullRHI')
if ($LASTEXITCODE) { throw 'Host import stopped. Keep this ticket for inspection. Do not replay.' }
$reports=@(Get-ChildItem -LiteralPath (Join-Path $target 'Saved/StoneDust') -File -Recurse -Filter 'saved.json')
if ($reports.Count -ne 1) { throw 'No unambiguous host receipt. Do not publish.' }
$report=Get-Content -LiteralPath $reports[0].FullName -Encoding UTF8 -Raw | ConvertFrom-Json
if (@($report.saved.PSObject.Properties).Count -ne 22 -or $report.livePublished -ne $false) { throw 'Incomplete host receipt.' }
Write-Output $reports[0].FullName
