param(
    [Parameter(Mandatory = $true)][string]$ScriptPath,
    [Parameter(Mandatory = $true)][string]$LogPath,
    [switch]$D3D12
)
$ErrorActionPreference = 'Stop'
$logDir = Split-Path -Parent $LogPath
if ($logDir) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }

$gate = [Threading.Mutex]::new($false, 'Local\CodexUeMcp-Port-8000')
$held = $false
try {
    try { $held = $gate.WaitOne() } catch [Threading.AbandonedMutexException] { $held = $true }
    while ($true) {
        $busy = @(Get-CimInstance Win32_Process | Where-Object {
            $_.Name -in @('cl.exe', 'link.exe', 'UnrealBuildTool.exe') -or
            ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or
            ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'D:[\/]FPS3D[\/]FPSGAME')
        })
        if (-not $busy.Count) { break }
        try { Wait-Process -Id $busy[0].ProcessId -Timeout 30 -ErrorAction Stop } catch [System.TimeoutException] {} catch {
            if (Get-Process -Id $busy[0].ProcessId -ErrorAction SilentlyContinue) { throw }
        }
    }

    $ueCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
    $argsList = @(
        'D:/FPS3D/FPSGAME/FPSGAME.uproject',
        '-unattended', '-nop4', '-nosplash', '-nosound'
    )
    if ($D3D12) {
        $argsList += @('-AllowCommandletRendering', '-d3d12', '-NoLoadStartupPackages', "-abslog=$LogPath", "-ExecutePythonScript=$ScriptPath")
    } else {
        $argsList += @('-nullrhi', "-abslog=$LogPath", '-run=pythonscript', "-script=$ScriptPath")
    }
    & $ueCmd @argsList *> ($LogPath + '.stdout.txt')
    $rc = $LASTEXITCODE
    Write-Host "UE_SCRIPT_EXIT=$rc"
    exit $rc
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
