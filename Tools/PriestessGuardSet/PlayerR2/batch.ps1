param([ValidateSet('capture','make','review','reframe','flex')][string]$Stage,[string]$Version='Before')
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$env:PG_PROJECT=$p
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PG_REVIEW='F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/PlayerR2_20261226'
$env:PG_REVIEW_PASS=$Version
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$exe=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [System.Threading.AbandonedMutexException] {$held=$true}
    New-Item -ItemType Directory -Path "$env:PG_REVIEW/$Version" -Force | Out-Null
    $log="$env:PG_REVIEW/${Version}_${Stage}_$(Get-Date -Format yyyyMMdd_HHmmss).log"
    $mode=@('-NullRHI','-NoShaderCompile')
    if($Stage -in @('review','reframe','flex')){$mode=@('-RenderOffscreen','-AllowCommandletRendering','-d3d12')}
    $hostpath="$env:FPS_ART_PRODUCTION/PriestessGuardSet20261222/PlayerR1/Review/NativeHost/FPSGAME.uproject"
    $cache=Join-Path (Split-Path $env:FPS_ART_PRODUCTION) 'Caches/DerivedDataCache'
    Write-Output $log
    & $exe $hostpath /Engine/Maps/Entry -run=pythonscript "-script=$PSScriptRoot/$Stage.py" @mode -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoPythonPipInstall -NoAssetRegistryCacheWrite "-ini:Engine:[/Script/Engine.AnimationSettings]:bTickAnimationOnSkeletalMeshInit=True" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" "-abslog=$log" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'R2_ARM|PG_VIEW pose|Traceback|Python: Error|Fatal error|Module.*missing'){Write-Output $_}}
    if($LASTEXITCODE){throw "Commandlet stopped. See $log"}
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
