<#
.SYNOPSIS
  FPSGAME Local NVIDIA MotionBricks Launcher (E:\Tools\motionbricks, RTX 3080 Ti + TensorRT 10.8).

.EXAMPLE
  # Launch interactive 3D SOMA Scene Preview (walk/run/crouch/vault/sit/zombie styles)
  powershell -File Tools/MotionPipeline/run_motionbricks.ps1 -App scene_preview -Precision fp16

  # Launch interactive 3D Inbetweener
  powershell -File Tools/MotionPipeline/run_motionbricks.ps1 -App inbetweener -Precision fp16

  # Launch Smart Primitive / Scene Editor
  powershell -File Tools/MotionPipeline/run_motionbricks.ps1 -App smart_primitive_editor
  powershell -File Tools/MotionPipeline/run_motionbricks.ps1 -App scene_editor

  # Run headless FPSGAME SMPL-H 22 bridge export
  powershell -File Tools/MotionPipeline/run_motionbricks.ps1 -App bridge inbetween --context-bvh ... --out-npz ...
#>
$ErrorActionPreference = "Stop"

$App = "scene_preview"
$Precision = "fp16"
$MotionBricksRoot = "E:\Tools\motionbricks"
$ExtraArgs = New-Object System.Collections.Generic.List[string]

$i = 0
while ($i -lt $args.Count) {
    $tok = [string]$args[$i]
    if ($tok -ieq "-App" -and ($i + 1) -lt $args.Count) {
        $App = [string]$args[$i + 1]
        $i += 2
    } elseif ($tok -ieq "-Precision" -and ($i + 1) -lt $args.Count) {
        $Precision = [string]$args[$i + 1]
        $i += 2
    } elseif ($tok -ieq "-MotionBricksRoot" -and ($i + 1) -lt $args.Count) {
        $MotionBricksRoot = [string]$args[$i + 1]
        $i += 2
    } elseif ($tok -eq "--") {
        $i += 1
        while ($i -lt $args.Count) {
            $ExtraArgs.Add([string]$args[$i])
            $i += 1
        }
    } else {
        $ExtraArgs.Add($tok)
        $i += 1
    }
}

$PyExe = Join-Path $MotionBricksRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    throw "MotionBricks venv not found at $PyExe. Check $MotionBricksRoot installation."
}

$env:MOTIONBRICKS_ROOT = $MotionBricksRoot
$env:UV_CACHE_DIR = "E:\Tools\.uv_cache"
$env:UV_PYTHON_INSTALL_DIR = "E:\Tools\.uv_python"
$env:WARP_CACHE_DIR = "E:\Tools\.warp_cache"

$BridgeScript = Join-Path $PSScriptRoot "motionbricks_bridge.py"
$Fwd = $ExtraArgs.ToArray()

Push-Location $MotionBricksRoot
try {
    switch ($App.ToLowerInvariant()) {
        "scene_preview" {
            & $PyExe -m app.scene_preview --scene assets/scenes/soma_gym.scene.json --model-precision $Precision @Fwd
        }
        "inbetweener" {
            & $PyExe -m app.inbetweener_demo --model-precision $Precision @Fwd
        }
        "smart_primitive_editor" {
            & $PyExe -m app.smart_primitive_editor @Fwd
        }
        "scene_editor" {
            & $PyExe -m app.scene_editor @Fwd
        }
        "bridge" {
            & $PyExe $BridgeScript @Fwd
        }
        default {
            throw "Unknown -App '$App'. Valid values: scene_preview, inbetweener, smart_primitive_editor, scene_editor, bridge"
        }
    }
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}
