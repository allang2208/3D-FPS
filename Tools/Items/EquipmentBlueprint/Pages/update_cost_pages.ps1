param(
    [string]$UnrealCmd = 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$logDir=Join-Path $project 'Work/EquipmentBlueprint/MetalOnly'
[IO.Directory]::CreateDirectory($logDir) | Out-Null
$run=Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$log=Join-Path $logDir "import-$run.log"
$scriptPath=Join-Path $PSScriptRoot 'update_cost_pages.py'
$projFile=Join-Path $project 'FPSGAME.uproject'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
$before=$env:FPS_FOLIO_UPDATE_HEADLESS
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    $editor=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" |
        Where-Object { $_.CommandLine -match 'FPSGAME.uproject' }
    if ($editor) {
        $gate.ReleaseMutex()
        $held=$false
        & (Join-Path $project 'Tools/AssetPipeline/mcp_call_codex.ps1') -PythonScript $scriptPath -OutputFile "$log.json" -MaxOutputChars 1600 -QueueWaitSeconds 1800 -RequestTimeoutSeconds 600
        if ((Get-Content -LiteralPath "$log.json" -Raw) -notmatch 'COST_PAGE_COMPLETE') {
            throw "The editor did not report a completed pages import. See $log.json"
        }
    } else {
        $env:FPS_FOLIO_UPDATE_HEADLESS='1'
        & $UnrealCmd $projFile '-run=pythonscript' "-script=$scriptPath" '-unattended' '-NullRHI' '-nop4' '-nosplash' '-nosound' '-NoLiveCoding' '-NoAssetRegistryCacheWrite' "-abslog=$log" *> "$log.stdout.txt"
        $code=$LASTEXITCODE
        Write-Output "EquipmentBlueprint UE import exit $code ($log)"
        Select-String -LiteralPath $log -Pattern 'COST_PAGE_|LogPython: Error|Error:' | Select-Object -Last 24 | ForEach-Object Line
        if ($code -ne 0 -or !(Select-String -LiteralPath $log -SimpleMatch 'COST_PAGE_COMPLETE 10' -Quiet)) {throw "Design pages import exited with $code"}
    }
} finally {
    $env:FPS_FOLIO_UPDATE_HEADLESS=$before
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
