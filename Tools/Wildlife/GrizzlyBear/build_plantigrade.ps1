# Offline only. Choose a new root for every iteration and keep R1 intact.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$SourceR1,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [Parameter(Mandatory)][string]$PythonExe,
    [Parameter(Mandatory)][string]$BlenderExe
)
$ErrorActionPreference = 'Stop'
$src=(Resolve-Path -LiteralPath $SourceR1).ProviderPath
$out=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
if(Test-Path -LiteralPath $out){throw "Select an unused batch directory. Already exists: $out"}
if(!(Test-Path -LiteralPath (Join-Path $src 'Rig\BearMotion.npz'))){throw 'The original R1 skin and bind data are required.'}
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='4'
& $PythonExe "$PSScriptRoot\plantigrade.py" $src $out
if ($LASTEXITCODE -ne 0){throw 'Plantigrade solve failed.'}
& $BlenderExe -b --factory-startup --disable-autoexec -t 6 --python-exit-code 1 --python "$PSScriptRoot\author_bear.py" -- $out --plantigrade $src
if ($LASTEXITCODE -ne 0){throw 'Unable to author master and game meshes.'}
& $BlenderExe -b --factory-startup --disable-autoexec "$out\Master\SK_GrizzlyBear_R2.blend" -t 6 --python-exit-code 1 --python "$PSScriptRoot\export_glb.py" -- $out
if ($LASTEXITCODE -ne 0){throw 'Unable to export animated GLB.'}
