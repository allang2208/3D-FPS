$ErrorActionPreference='Stop'
$project='D:/FPS3D/FPSGAME'
$out='F:/FPSGAMEData/ArtProduction/SulfurMine/R1-20261227'
$invokePy="$project/Tools/Build/Invoke-UEPython.ps1"
$artDir='C:/Users/allan/.gemini/antigravity/brain/2fad6215-ef05-470d-9a4a-e5610520c537'

New-Item -ItemType Directory -Force -Path "$out/Logs" | Out-Null

function Run-Step([string]$label, [string]$scriptPath, [string[]]$opts, [string]$logName) {
    $logPath = "$out/Logs/$logName.log"
    Write-Output "=== [$label] Submitting via V3.2 Invoke-UEPython.ps1 ==="
    & $invokePy -ScriptPath $scriptPath -Options $opts -OutputPath $logPath
    if ($LASTEXITCODE -ne 0) {
        if (Test-Path $logPath) {
            Select-String -Path $logPath -Pattern 'Error:|Traceback|Exception|SM-' -ErrorAction SilentlyContinue | Select-Object -Last 35 | ForEach-Object { $_.Line }
        }
        throw "$label failed with exit code $LASTEXITCODE"
    }
    if (Test-Path $logPath) {
        Select-String -Path $logPath -Pattern 'SM-R1|SM-D3D12|SM-AUDIT' -ErrorAction SilentlyContinue | Select-Object -Last 35 | ForEach-Object { $_.Line }
    }
}

# 1) Install SulfurMine V6 (Horizontal 2x1 SM_SulfurCake + MI_sulfurCake + Complete Dual-State Ruin Default)
Run-Step 'INSTALL' "$project/Tools/WorldGeneration/SulfurMine/install_sulfur_mine_r1.py" @(
    '-NullRHI','-AssetGatherAll=false'
) 'install-v6'

# 2) D3D12 SM6 Dual-State Visual Capture (6 Ruined views + 6 Restored comparison views + Night Lighting Gate!)
Run-Step 'D3D12-QA' "$project/Tools/WorldGeneration/SulfurMine/capture_sulfur_mine_d3d12_qa.py" @(
    '-RenderOffscreen','-AllowCommandletRendering','-d3d12','-windowed','-ResX=1280','-ResY=720','-NoCrashDialog'
) 'd3d12-qa-v6'

# Compose V6 QA contact boards (Ruined 6-Pack, Ruined-vs-Restored Compare, SulfurCake-vs-GoldIngot!)
python "$project/Tools/WorldGeneration/SulfurMine/compose_d3d12_qa_boards.py" "$artDir"
if ($LASTEXITCODE -ne 0) { throw "compose_d3d12_qa_boards.py failed ($LASTEXITCODE)" }

# 3) Cold-Reload Closeout Audit (Dual-state Ruin/Restored grounding, collision, walkability, horizontal SulfurCake!)
Run-Step 'AUDIT' "$project/Tools/WorldGeneration/SulfurMine/audit_sulfur_mine_closeout.py" @(
    '-NullRHI','-AssetGatherAll=false'
) 'audit-v6'

Write-Output "=== [SULFURMINE-V6-PIPELINE-ALL-PASSED] ==="
