param([Parameter(Mandatory)][string]$Stage,[int]$Batches=1)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
if ($Stage -notmatch '^[a-zA-Z0-9_]+$') {throw 'Invalid Kaitlin stage name.'}
$entry=Get-Item -LiteralPath (Join-Path $PSScriptRoot ($Stage+'.py'))
if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Expected a physical Python source.' }
if ($Batches -ne 1) {throw 'One submission per operation. Read the previous contact receipt before continuing.'}
if ($Stage -in @('assemble','extract_native','export_full_body','prepare_source','migrate_native')) {throw 'This is not a contact stage.'}
& (Join-Path $queue 'Invoke-UEPython.ps1') -ScriptPath $entry.FullName -Options @('-nullrhi')
