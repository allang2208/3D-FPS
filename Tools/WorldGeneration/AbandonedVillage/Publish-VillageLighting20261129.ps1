<#
.SYNOPSIS
Runs headless UE 5.8 rebalancing of L_AbandonedVillage interior/yard lights (with Before backup)
and captures a 6-view D3D12 nighttime visual QA contact sheet (Road Lamps 3x, Gunshop/Bakery/MagicShop
soft interiors, Player Torch 2x, Staff G-Key Light 2x).
#>
param(
    [switch]$SkipRebalance,
    [string]$BatchDir = 'F:/FPSGAMEData/ArtProduction/VillageLighting/Pass20261129',
    [string]$ReviewDir = 'F:/FPSGAMEData/ArtReviews/VillageLighting/Pass20261129'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path "$PSScriptRoot/../../..").Path
$cmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$captureOut = Join-Path $ReviewDir 'UE5Captures'
New-Item -ItemType Directory -Force -Path $BatchDir, $captureOut | Out-Null

function Invoke-UePython {
    param([string]$ScriptPath, [string]$Tag, [switch]$WithRendering, [hashtable]$ExtraEnv = @{})
    $run = Join-Path $BatchDir ("Host-$Tag-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    $stage = Join-Path $run 'Host'
    $binary = Join-Path $stage 'Binaries/Win64'
    New-Item -ItemType Directory -Force -Path $binary | Out-Null

    $gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
    $held = $false
    try {
        try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
        Copy-Item -LiteralPath "$project/FPSGAME.uproject" -Destination $stage
        Copy-Item -Recurse -LiteralPath "$project/Config" -Destination $stage
        foreach ($name in 'Content','Plugins','Shaders') {
            New-Item -ItemType Junction -Path "$stage/$name" -Target "$project/$name" | Out-Null
        }
        $manifest = Get-Content -Raw -LiteralPath "$project/Binaries/Win64/UnrealEditor.modules" | ConvertFrom-Json
        foreach ($name in @('UnrealEditor.modules') + @($manifest.Modules.PSObject.Properties.Value)) {
            Copy-Item -LiteralPath "$project/Binaries/Win64/$name" -Destination $binary
        }
        $env:UE_SKIP_UBT_SDK_SETUP = '1'
        foreach ($k in $ExtraEnv.Keys) { Set-Item -Path "Env:$k" -Value $ExtraEnv[$k] }

        $params = @(
            ('"' + $stage + '/FPSGAME.uproject"'), '/Engine/Maps/Entry', '-run=pythonscript',
            ('-script="' + $ScriptPath + '"'), '-unattended', '-nop4', '-nosplash', '-nosound', '-Multiprocess',
            '-AssetGatherAll=false', '-NoAssetRegistryCacheWrite',
            '-AllowCommandletRendering', '-RenderOffscreen', '-windowed', '-ResX=1600', '-ResY=1200',
            '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
            '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
            '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
            ('-abslog="' + $run + '/' + $Tag + '.log"'),
            '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
            '-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False'
        )
        $proc = Start-Process -FilePath $cmd -ArgumentList $params -WindowStyle Hidden -Wait -PassThru
        Select-String -Path "$run/$Tag.log" -Pattern 'VILLAGE_LIGHTS_REBALANCED|VILLAGE_LIGHTING_CAPTURE_OK|Traceback|LogPython: Error|Fatal error' | Select-Object -Last 20
        if ($proc.ExitCode -ne 0) {
            throw "UE Python step '$Tag' failed (exit=$($proc.ExitCode)). See $run/$Tag.log"
        }
    } finally {
        if ($held) { $gate.ReleaseMutex() }
        $gate.Dispose()
    }
}

if (-not $SkipRebalance) {
    Invoke-UePython -ScriptPath (Join-Path $PSScriptRoot 'rebalance_village_lights_20261129.py') -Tag 'Rebalance' -WithRendering -ExtraEnv @{
        VILLAGE_LIGHTING_BATCH = $BatchDir
    }
}

Invoke-UePython -ScriptPath (Join-Path $PSScriptRoot 'capture_village_lighting_20261129.py') -Tag 'CaptureNight' -WithRendering -ExtraEnv @{
    VILLAGE_LIGHTING_CAPTURE_OUT = $captureOut
}

$sheetPath = Join-Path $ReviewDir 'village_lighting_20261129_6view_sheet.png'
$stitchPy = @"
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out_dir = Path(r'$captureOut')
rows = json.loads((out_dir / 'captures-manifest.json').read_text(encoding='utf-8'))
tw, th, pad, bar = 800, 450, 16, 40
W, H = pad + 3 * (tw + pad), pad + 2 * (th + bar + pad)
sheet = Image.new('RGB', (W, H), (14, 16, 20))
dr = ImageDraw.Draw(sheet)
fp = Path('C:/Windows/Fonts/msyhbd.ttc')
font = ImageFont.truetype(str(fp), 18) if fp.exists() else ImageFont.load_default()

for idx, item in enumerate(rows[:6]):
    r, c = divmod(idx, 3)
    x = pad + c * (tw + pad)
    y = pad + r * (th + bar + pad)
    im = Image.open(item['file']).convert('RGB').resize((tw, th), Image.Resampling.LANCZOS)
    sheet.paste(im, (x, y + bar))
    dr.rectangle([x, y, x + tw, y + bar], fill=(28, 32, 40))
    dr.text((x + 12, y + bar // 2), item['title'], fill=(245, 228, 190), font=font, anchor='lm')
    dr.rectangle([x, y, x + tw, y + bar + th], outline=(82, 90, 106), width=2)

dest = Path(r'$sheetPath')
sheet.save(dest)
print('NIGHT_LIGHTING_SHEET_SAVED', dest)
"@
$stitchPy | python -
