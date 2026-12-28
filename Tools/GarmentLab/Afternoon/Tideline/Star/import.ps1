# Same exclusion and commandlet flags as the Afternoon garment publisher.
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../../..").Path
$source="$project/SourceAssets/Afternoon/Tideline/R2"
$script=Join-Path $PSScriptRoot 'publish_ue.py'
$log="$source/Logs/StarImport.log"
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    $editors=Get-CimInstance Win32_Process -Filter "Name = 'UnrealEditor.exe'" | Where-Object {$_.CommandLine -like '*FPSGAME.uproject*'}
    if ($editors) {
        $gate.ReleaseMutex()
        $held=$false
        & "$project/Tools/AssetPipeline/mcp_call_codex.ps1" -PythonScript $script -OutputFile "$log.json" -QueueWaitSeconds 1800 -RequestTimeoutSeconds 900 -MaxOutputChars 3000
        if ((Get-Content -Raw -LiteralPath "$log.json") -notmatch 'AFTERNOON_STAR_SAVED') {throw "See $log.json"}
    } else {
        $cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
        $cache='F:/FPSGAMEData/Caches/DerivedDataCache'
        & $cmd "$project/FPSGAME.uproject" /Engine/Maps/Entry -run=pythonscript "-script=$script" -unattended -NullRHI -nosplash -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoPythonPipInstall -NoCrashDialog -NoAssetRegistryCacheWrite -corelimit=4 "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" "-abslog=$log" -NoTurnkey -NoAutoSDK -Multiprocess -stdout -FullStdOutLogOutput | ForEach-Object { if($_ -match 'AFTERNOON_|LogPython: Error|Fatal error|Module.*missing'){Write-Output $_} }
        if ($LASTEXITCODE){throw "Commandlet stopped. See $log"}
    }
    Copy-Item -LiteralPath "$source/saved_asset.json" -Destination 'F:/FPSGAMEData/ArtProduction/Afternoon/Tideline/R2/published.json'
} finally {
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
