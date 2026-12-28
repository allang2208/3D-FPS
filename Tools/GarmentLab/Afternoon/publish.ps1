# Use the project's existing UE bridge lock. Never start an interactive editor.
param([switch]$Heads,[switch]$Fitted,[switch]$Atelier,[switch]$Shell,[switch]$Nacre,[switch]$Contour,[switch]$SampleContour,[switch]$Tide,[switch]$SampleStride,[switch]$Stride,[switch]$Bias,[switch]$Sky,[switch]$Lantern,[switch]$Wisp,[switch]$Carry)
if ($PSBoundParameters.Values.Where({$_ -eq $true}).Count -gt 1) {throw 'Choose one edition per publish'}
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../..").Path
$target=if ($Heads) {'Afternoon/Heads/R2'} elseif ($Fitted) {'Afternoon/Garments/R4'} elseif($Atelier) {'Afternoon/Garments/R5'} else {'Afternoon/Garments/R3'}
if ($Shell) {$target='Afternoon/Garments/R6'}
if ($Nacre) {$target='Afternoon/Garments/R7'}
if ($Contour -or $SampleContour) {$target='Afternoon/Garments/R8'}
if ($Tide) {$target='Afternoon/Garments/R9'}
if ($SampleStride -or $Stride) {$target='Afternoon/Garments/R10'}
if ($Bias) {$target='Afternoon/Garments/R11'}
if ($Sky) {$target='Afternoon/Heads/R12'}
if ($Lantern) {$target='Afternoon/Heads/R13'}
if ($Wisp) {$target='Afternoon/Heads/R14'}
if ($Carry) {$target='Afternoon/Garments/R15'}
$batch=Join-Path 'F:/FPSGAMEData/ArtProduction' $target
New-Item -ItemType Directory -Path $batch -Force | Out-Null
$log=Join-Path $batch ("publish-"+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'.log')
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$script=if($Heads) {Join-Path $PSScriptRoot 'Heads/publish_ue.py'} elseif ($Fitted) {Join-Path $PSScriptRoot 'Fit/publish_ue.py'} elseif($Atelier) {Join-Path $PSScriptRoot 'Atelier/publish_ue.py'} else {Join-Path $PSScriptRoot 'publish_ue.py'}
if ($Shell) {$script=Join-Path $PSScriptRoot 'Shell/publish_ue.py'}
if ($Nacre) {$script=Join-Path $PSScriptRoot 'Nacre/publish_ue.py'}
if ($Contour) {$script=Join-Path $PSScriptRoot 'Contour/publish_ue.py'}
if ($SampleContour) {$script=Join-Path $PSScriptRoot 'Contour/motion.py'}
if ($Tide) {$script=Join-Path $PSScriptRoot 'Tide/publish_ue.py'}
if ($SampleStride) {$script=Join-Path $PSScriptRoot 'Stride/capture.py'}
if ($Stride) {$script=Join-Path $PSScriptRoot 'Stride/publish_ue.py'}
if ($Bias) {$script=Join-Path $PSScriptRoot 'Bias/publish_ue.py'}
if ($Sky) {$script=Join-Path $PSScriptRoot 'Sky/publish_ue.py'}
if ($Lantern) {$script=Join-Path $PSScriptRoot 'Lantern/publish_ue.py'}
if ($Wisp) {$script=Join-Path $PSScriptRoot 'Wisp/publish_ue.py'}
if ($Carry) {$script=Join-Path $PSScriptRoot 'Carry/publish_ue.py'}
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    $editors=Get-CimInstance Win32_Process -Filter "Name = 'UnrealEditor.exe'" | Where-Object {$_.CommandLine -like '*FPSGAME.uproject*'}
    if ($editors) {
        $gate.ReleaseMutex()
        $held=$false
        & "$project/Tools/AssetPipeline/mcp_call_codex.ps1" -PythonScript $script -OutputFile "$log.json" -QueueWaitSeconds 1800 -RequestTimeoutSeconds 900 -MaxOutputChars 3000
        if ((Get-Content -Raw -LiteralPath "$log.json") -notmatch 'AFTERNOON_COMPLETE') { throw "See $log.json" }
    } else {
        $cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
        $cache='F:/FPSGAMEData/Caches/DerivedDataCache'
        Write-Output $log
        # The standalone optical pass publishes authored meshes only. It has
        # no target SDK or packaging dependency. Keep the same UE bridge lock.
        $assetOptions=@()
        if ($Lantern -or $Wisp -or $Carry) { $assetOptions=@('-NoTurnkey','-NoAutoSDK','-Multiprocess') }
        & $cmd "$project/FPSGAME.uproject" /Engine/Maps/Entry -run=pythonscript "-script=$script" -unattended -NullRHI -nosplash -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoPythonPipInstall -NoCrashDialog -NoAssetRegistryCacheWrite -corelimit=4 "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" "-abslog=$log" @assetOptions -stdout -FullStdOutLogOutput | ForEach-Object { if($_ -match 'AFTERNOON_|LogPython: Error|Fatal error|Module.*missing'){Write-Output $_} }
        if ($LASTEXITCODE){throw "Commandlet stopped. See $log"}
    }
} finally {
    if ($held) {$gate.ReleaseMutex()}
    $gate.Dispose()
}
