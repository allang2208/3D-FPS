param(
    [Parameter(Mandatory = $true)][string]$InputNpz,
    [Parameter(Mandatory = $true)][string]$TargetRig,
    [Parameter(Mandatory = $true)][string]$OutputFbx,
    [string]$OutputBlend = '',
    [string]$ReportJson = '',
    [string]$BoneMap = '',
    [int]$Fps = 60,
    [int]$SmoothWindow = 7,
    [double]$YawOffsetDeg = 0.0,
    [ValidateSet('in_place', 'root_motion', 'pelvis')][string]$RootMode = 'in_place',
    [switch]$FootLock,
    [switch]$SecondaryMotion,
    [switch]$Loop,
    [int]$LoopBlendFrames = 12,
    [string]$ActionName = 'MotionPolished',
    [string]$BlenderExe = 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $BlenderExe)) {
    throw "Blender executable not found: $BlenderExe"
}

$scriptPath = Join-Path $PSScriptRoot 'retarget_polish_blender.py'
$bArgs = @(
    '--background',
    '--factory-startup',
    '--python-exit-code', '1',
    '--python', $scriptPath,
    '--',
    '--input-npz', (Resolve-Path -LiteralPath $InputNpz).Path,
    '--target-rig', (Resolve-Path -LiteralPath $TargetRig).Path,
    '--output-fbx', $OutputFbx,
    '--fps', "$Fps",
    '--smooth-window', "$SmoothWindow",
    '--yaw-offset-deg', "$YawOffsetDeg",
    '--root-mode', $RootMode,
    '--loop-blend-frames', "$LoopBlendFrames",
    '--action-name', $ActionName
)

if ($OutputBlend) { $bArgs += @('--output-blend', $OutputBlend) }
if ($ReportJson) { $bArgs += @('--report-json', $ReportJson) }
if ($BoneMap) { $bArgs += @('--bone-map', (Resolve-Path -LiteralPath $BoneMap).Path) }
if ($FootLock) { $bArgs += '--foot-lock' }
if ($SecondaryMotion) { $bArgs += '--secondary-motion' }
if ($Loop) { $bArgs += '--loop' }

& $BlenderExe @bArgs
if ($LASTEXITCODE -ne 0) {
    throw "Blender motion polish failed (exit=$LASTEXITCODE)."
}
