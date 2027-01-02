# Invoke only under Tools/Build/Invoke-QueuedTask.ps1 -Kind Commandlet -AssetMutex.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Python)
$ErrorActionPreference='Stop'
$ticket=$env:FPSGAME_QUEUE_BATCH
if ($ticket -notmatch '^\d{19}-[a-f0-9]{32}$') { throw 'V4.2 ticket required' }
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$wk=Join-Path $root 'Work/SearchlightRetopo-20270102'
$hostProject=Join-Path $wk ("Host-"+$ticket+"/SearchlightR3.uproject")
$stage=Join-Path $PSScriptRoot 'deploy.py'
$runner=Join-Path $root 'Tools/Build/Invoke-UEPython.ps1'
& $Python -B -X utf8 $stage prepare
if ($LASTEXITCODE) { throw 'No candidate launch. Preserve the current edition.' }
& $runner -ScriptPath (Join-Path $PSScriptRoot 'author_ue.py') -ProjectFile $hostProject -OutputPath (Join-Path $wk ("candidate-"+$ticket+".log")) -Options @('-NullRHI','-NoShaderCompile')
if ($LASTEXITCODE) { throw 'Host creation failed. The live project was not saved.' }
& $Python -B -X utf8 $stage publish
if ($LASTEXITCODE) { throw 'Stop and inspect the stage records. No automatic replay.' }
& $runner -ScriptPath (Join-Path $PSScriptRoot 'readback.py') -OutputPath (Join-Path $wk ("official-"+$ticket+".log")) -Options @('-NullRHI','-NoShaderCompile')
if ($LASTEXITCODE) { throw 'Preserve the existing switched files. Do not rerun publishing.' }
& $Python -B -X utf8 $stage finish
if ($LASTEXITCODE) { throw 'Readback or consumer mismatch. Preserve both versions.' }
