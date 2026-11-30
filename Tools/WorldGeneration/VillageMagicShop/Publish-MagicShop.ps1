param(
    [string]$Run = "F:\FPSGAMEData\ArtProduction\HillsVillageMagicShop\R1",
    [string]$Script = "import_magic_shop_assets.py",
    [switch]$PublishOnly,
    [switch]$StageOnly
)
$ErrorActionPreference = 'Stop'

if (-not $StageOnly -and (Get-Process -Name "UnrealEditor" -ErrorAction SilentlyContinue)) {
    throw "UnrealEditor GUI is running; refusing to run publish."
}

$project = (Resolve-Path "$PSScriptRoot/../../..").Path
$rel = 'Content/WorldGeneration/TemperateHills/VillageMagicShop'
$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false

try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }

    if (-not $PublishOnly) {
        New-Item -ItemType Directory -Path "$Run/$rel", "$Run/Config" -Force | Out-Null

        $src = Join-Path $project 'Content'
        $dst = Join-Path $Run 'Content'
        foreach ($branch in 'WorldGeneration', 'TemperateHills', 'VillageMagicShop') {
            foreach ($dir in Get-ChildItem -LiteralPath $src -Directory) {
                $target = Join-Path $dst $dir.Name
                if ($dir.Name -ne $branch -and !(Test-Path -LiteralPath $target)) {
                    New-Item -ItemType Junction -Path $target -Target $dir.FullName | Out-Null
                }
            }
            $src = Join-Path $src $branch
            $dst = Join-Path $dst $branch
        }

        @{
            FileVersion = 3
            EngineAssociation = '5.8'
            Plugins = @(
                @{ Name = 'GeometryScripting'; Enabled = $true },
                @{ Name = 'EditorScriptingUtilities'; Enabled = $true },
                @{ Name = 'PythonScriptPlugin'; Enabled = $true }
            )
        } | ConvertTo-Json -Depth 4 | Set-Content "$Run/MagicShop.uproject" -Encoding utf8

        @('[ConsoleVariables]', 'r.VirtualTextures=1', 'r.AllowStaticLighting=0') | Set-Content "$Run/Config/DefaultEngine.ini"

        $cmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
        $argsList = @(
            ('"' + $Run + '/MagicShop.uproject"'),
            '/Engine/Maps/Entry',
            '-run=pythonscript',
            ('-script="' + $PSScriptRoot + '/' + $Script + '"'),
            '-NullRHI', '-nosound', '-nosplash', '-nop4', '-unattended', '-Multiprocess',
            '-NoAssetRegistryCacheWrite', '-AssetGatherAll=false',
            '-ini:Engine:[SystemSettings]:Editor.AsyncStaticMeshCompilation=0',
            '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
            '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen',
            '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
            ('-abslog="' + $Run + '/author.log"')
        )

        $result = Start-Process $cmd -ArgumentList $argsList -WindowStyle Hidden -Wait -PassThru
        if ($result.ExitCode -ne 0 -or !(Test-Path "$Run/magicshop-imported.json")) {
            Select-String -Path "$Run/author.log" -Pattern 'Traceback|LogPython: Error|Error:|Fatal error' | Select-Object -Last 20
            throw "MagicShop headless import failed (exit=$($result.ExitCode)). Inspect $Run/author.log"
        }
    }

    if ($StageOnly) {
        Write-Host "Staged MagicShop assets in $Run (skipped live Content publish due to -StageOnly)."
        return
    }

    $liveRoot = Join-Path $project $rel
    $stageRoot = (Resolve-Path "$Run/$rel").Path
    New-Item -ItemType Directory -Path $liveRoot -Force | Out-Null
    $publishedFiles = @()
    Get-ChildItem -LiteralPath $stageRoot -Recurse -File | ForEach-Object {
        $subRel = $_.FullName.Substring($stageRoot.Length).TrimStart('\', '/')
        $live = Join-Path $liveRoot $subRel
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $live) | Out-Null
        Copy-Item -LiteralPath $_.FullName -Destination "$live.$PID.pending" -Force
        if (Test-Path -LiteralPath $live) {
            $backup = Join-Path "$Run/Before/$rel" $subRel
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $backup) | Out-Null
            [IO.File]::Replace("$live.$PID.pending", $live, $backup)
        } else {
            [IO.File]::Move("$live.$PID.pending", $live)
        }
        $publishedFiles += ($subRel -replace '\\', '/')
    }

    $receipt = @{
        batch = $Run
        published_at = (Get-Date).ToString("o")
        target = "/Game/WorldGeneration/TemperateHills/VillageMagicShop"
        file_count = $publishedFiles.Count
        files = $publishedFiles
    }
    $receipt | ConvertTo-Json -Depth 4 | Set-Content "$Run/publish-receipt.json" -Encoding utf8
    Write-Host "Published $($publishedFiles.Count) files to $liveRoot"
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
