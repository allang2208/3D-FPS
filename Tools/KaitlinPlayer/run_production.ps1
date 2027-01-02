param([Parameter(Mandatory)][string]$Stage)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
if ($Stage -notmatch '^[a-zA-Z0-9_]+$') {throw 'Invalid Kaitlin stage name.'}
$entry=Get-Item -LiteralPath (Join-Path $PSScriptRoot ($Stage+'.py'))
if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Expected a physical Python source.' }
if ($Stage -in @('assemble','extract_native','export_full_body','prepare_source','migrate_native')) {throw 'Use the standalone host route for this step.'}
& (Join-Path $queue 'Invoke-UEPython.ps1') -ScriptPath $entry.FullName -Options @('-nullrhi')
