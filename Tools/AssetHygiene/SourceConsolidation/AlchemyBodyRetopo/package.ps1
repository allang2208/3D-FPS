# Call with Tools/Build/Invoke-QueuedTask.ps1 -Kind Commandlet -AssetMutex
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Python)
$ErrorActionPreference='Stop'
$ticket=$env:FPSGAME_QUEUE_BATCH
if ($ticket -notmatch '^\d{19}-[a-f0-9]{32}$') {throw 'Submit as one V4.2 commandlet.'}
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$runner=Join-Path $project 'Tools/Build/Invoke-UEPython.ps1'
$work=Join-Path $project 'Work/AlchemyBodyRetopo-20270102'
$driver=Join-Path $PSScriptRoot 'publish.py'
$hostProject=Join-Path $work ('Host-'+$ticket+'/AlchemyBody.uproject')
& $Python -B -X utf8 $driver create
if ($LASTEXITCODE) {throw 'Preflight refused. No changes.'}
& $runner -ScriptPath (Join-Path $PSScriptRoot 'author_ue.py') -ProjectFile $hostProject -Options @('-NullRHI','-NoShaderCompile') -OutputPath (Join-Path $work ('Build-'+$ticket+'.log'))
if ($LASTEXITCODE) {throw 'Preserve isolated import evidence.'}
& $Python -B -X utf8 $driver publish
if ($LASTEXITCODE) {throw 'Do not replay. Check the package and journal.'}
& $runner -ScriptPath (Join-Path $PSScriptRoot 'read_saved.py') -Options @('-NullRHI','-NoShaderCompile') -OutputPath (Join-Path $work ('Readback-'+$ticket+'.log'))
if ($LASTEXITCODE) {throw 'Readback incomplete. Do not republish.'}
& $Python -B -X utf8 $driver seal
if ($LASTEXITCODE) {throw 'Preserve both package states.'}
