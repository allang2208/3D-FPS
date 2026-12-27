param([string]$Pass='Studio')
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PG_REVIEW_PASS=$Pass
$env:PG_REVIEW='F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/PlayerR1_20261226'
$cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [System.Threading.AbandonedMutexException] {$held=$true}
    New-Item -ItemType Directory -Path "$env:PG_REVIEW/$Pass" -Force | Out-Null
    $log="$env:PG_REVIEW/${Pass}_$(Get-Date -Format yyyyMMdd_HHmmss).log"
    Write-Output $log
    $mode=@("-script=$PSScriptRoot/review.py",'-RenderOffscreen','-AllowCommandletRendering','-d3d12')
    if($Pass -eq 'Mesh'){$mode=@("-script=$PSScriptRoot/read_arms.py",'-NullRHI','-NoShaderCompile')}
    $project="$env:FPS_ART_PRODUCTION/PriestessGuardSet20261222/PlayerR1/Review/NativeHost/FPSGAME.uproject"
    if($Pass -eq 'Mesh'){$project="$p/FPSGAME.uproject"}
    $cache=Join-Path (Split-Path $env:FPS_ART_PRODUCTION) 'Caches/DerivedDataCache'
    & $cmd $project /Engine/Maps/Entry -run=pythonscript @mode -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoPythonPipInstall -NoAssetRegistryCacheWrite "-ini:Engine:[/Script/Engine.AnimationSettings]:bTickAnimationOnSkeletalMeshInit=True" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" "-abslog=$log" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'PG_VIEW|Traceback|Python: Error|Fatal error|Module.*missing'){Write-Output $_}}
    if($LASTEXITCODE){throw "Capture stopped. See $log"}
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
