# One-click offline crash analyzer for FPSGAME packaged QA builds and friend crash dumps.
# Read-only against game binaries & saves; optionally writes DiagnosticReport.md into the crash folder.
[CmdletBinding()]
param(
    [string]$CrashDir = 'F:\FPSGAMEData\Builds\QA\Current\Windows\FPSGAME\Saved\Crashes',
    [string]$QARoot = 'F:\FPSGAMEData\Builds\QA',
    [string]$ArchiveRoot = ('Y:\' + [char]0x5907 + [char]0x4efd + '\FPSGAME_QA_History'),
    [string]$EngineRoot = 'E:\Program Files (x86)\UE_5.8',
    [string]$PdbPath = '',
    [string]$OutFile = '',
    [switch]$All,
    [switch]$IncludeEnsures,
    [switch]$NoWrite
)

$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath("$PSScriptRoot/../../..")
$enginePy = Join-Path $EngineRoot 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
$python = if ([IO.File]::Exists($enginePy)) { $enginePy } else { 'python' }

$argsList = @(
    '-B', '-X', 'utf8',
    "$PSScriptRoot/inspect_crash.py",
    '--crash-dir', $CrashDir,
    '--qa-root', $QARoot,
    '--archive-root', $ArchiveRoot,
    '--project-root', $projectRoot,
    '--engine-root', $EngineRoot
)
if ($PdbPath) { $argsList += @('--pdb', $PdbPath) }
if ($OutFile) { $argsList += @('--out-file', $OutFile) }
if ($All) { $argsList += '--all' }
if ($IncludeEnsures) { $argsList += '--include-ensures' }
if ($NoWrite) { $argsList += '--no-write' }

& $python @argsList
exit $LASTEXITCODE
