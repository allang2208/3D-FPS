param(
    [Parameter(Mandatory = $true)][string]$ScriptPath,
    [Parameter(Mandatory = $true)][string]$LogPath,
    [switch]$D3D12,
    [string]$ProjectRoot = 'D:/FPS3D/FPSGAME',
    [string]$UeCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
)

$ErrorActionPreference = 'Stop'
$logDir = Split-Path -Parent $LogPath
if ($logDir) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }

# Wait only on active C++ compiler/linker/UBT builds so we never load DLLs mid-link;
# use UE 5.8 -Multiprocess -NoAssetRegistryCacheWrite with MCP/RemoteExec disabled
# so disjoint new packages in /Game/Weapons/HighlandClaymore20260922/ThirdPerson20261209
# bake & render cleanly without colliding with unrelated headless jobs or AssetRegistryCache.
while ($true) {
    $busy = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -in @('cl.exe', 'link.exe', 'UnrealBuildTool.exe') -or
        ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool')
    })
    if (-not $busy.Count) { break }
    Write-Host "[WAIT] Waiting for active build PID=$($busy[0].ProcessId) ($($busy[0].Name))..."
    try { Wait-Process -Id $busy[0].ProcessId -Timeout 30 -ErrorAction Stop } catch [System.TimeoutException] {} catch {}
}

$ueArgs = @(
    "$ProjectRoot/FPSGAME.uproject",
    '-unattended',
    '-nop4',
    '-nosplash',
    '-nosound',
    '-Multiprocess',
    '-NoAssetRegistryCacheWrite',
    '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',
    '-ini:Engine:[/Script/UnrealMCP.UnrealMCPSettings]:bAutoStartServer=False',
    "-abslog=$LogPath",
    '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
    '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen'
)
if ($D3D12) {
    $ueArgs += @(
        "-ExecutePythonScript=$ScriptPath",
        '-RenderOffscreen',
        '-AllowCommandletRendering',
        '-windowed',
        '-ResX=1280',
        '-ResY=720',
        '-d3d12'
    )
} else {
    $ueArgs += @(
        '-nullrhi',
        '-run=pythonscript',
        "-script=$ScriptPath"
    )
}

Write-Host "[RUN] $UeCmd $($ueArgs -join ' ')"
& $UeCmd @ueArgs *> ($LogPath + '.stdout.txt')
$code = $LASTEXITCODE
Write-Host "[EXIT] code=$code log=$LogPath"
if ($code -ne 0) {
    Get-Content -LiteralPath ($LogPath + '.stdout.txt') -Tail 40 -ErrorAction SilentlyContinue
    throw "UE5 headless task failed (exit=$code). Log: $LogPath"
}
