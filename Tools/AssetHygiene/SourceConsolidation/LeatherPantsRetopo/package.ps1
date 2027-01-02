# Run with Tools/Build/Invoke-QueuedTask.ps1 -Kind Commandlet -AssetMutex.
# All inner operations share the enclosing queue lease.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Python)
$ErrorActionPreference='Stop'
$ticket=$env:FPSGAME_QUEUE_BATCH
if ($ticket -notmatch '^\d{19}-[a-f0-9]{32}$') {throw 'Submit the complete work through the project queue.'}
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$runner=Join-Path $project 'Tools/Build/Invoke-UEHeavy.ps1'
$work=Join-Path $project 'Work/LeatherPantsRetopo-20270102'
$pythonEntry=Join-Path $PSScriptRoot 'publish.py'
function Invoke-LeatherMeshOperation([string]$mode) {
    $output=Join-Path $work ($mode+'-'+$ticket+'.log')
    & $runner -CommandletArguments @('-run=LeatherPantsRetopo',("-LeatherMode="+$mode),'-NullRHI','-NoShaderCompile','-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoTurnkey','-NoAutoSDK','-Multiprocess') -RequiredMB 12288 -AssetMutex -AllEditors -OutputPath $output
    if ($LASTEXITCODE -ne 0) {throw "Stopped: $mode"}
}
& $Python -B -X utf8 $pythonEntry preflight
if ($LASTEXITCODE -ne 0) {throw 'Source/plan changed; not started.'}
Invoke-LeatherMeshOperation 'Bake'
& $Python -B -X utf8 $pythonEntry publish
if ($LASTEXITCODE -ne 0) {throw 'Stopped; keep all existing packages, results and journal for inspection.'}
Invoke-LeatherMeshOperation 'Readback'
& $Python -B -X utf8 $pythonEntry readback
if ($LASTEXITCODE -ne 0) {throw 'Readback differs. Preserve both states and review without replay.'}
