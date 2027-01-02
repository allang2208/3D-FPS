[CmdletBinding()]
param([Parameter(Mandatory)][string]$Python)
$ErrorActionPreference='Stop'
$ticket=$env:FPSGAME_QUEUE_BATCH
if ($ticket -notmatch '^\d{19}-[a-f0-9]{32}$') {throw 'Submit through the build queue.'}
$root=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
& $Python -B -X utf8 (Join-Path $PSScriptRoot 'publish.py') switch
if ($LASTEXITCODE) {throw 'Publication halted. Preserve originals, stage and receipt without replay.'}
$log=Join-Path $root ('Work/SlingRetopo-20270102/Readback-'+$ticket+'.log')
$reader=Join-Path $PSScriptRoot 'read_saved.py'
& (Join-Path $root 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath $reader -Options @('-NullRHI','-NoShaderCompile') -OutputPath $log
if ($LASTEXITCODE) {throw 'Production readback requires review. Never repeat the switch.'}
