param([string]$Stage,[string]$Version='Before',[string]$Filter='all',[switch]$Init,[switch]$Render)
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$env:PG_PROJECT=$p
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PG_REVIEW='F:/FPSGAMEData/ArtReviews/Wardrobe20261226'
$env:WARD_FILTER=$Filter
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
    if($Render){$mode=@('-RenderOffscreen','-AllowCommandletRendering','-d3d12')}
    $hostpath="$env:FPS_ART_PRODUCTION/Wardrobe20261226/NativeHost/FPSGAME.uproject"
    $cache=Join-Path (Split-Path $env:FPS_ART_PRODUCTION) 'Caches/DerivedDataCache'
    if ($Init) { & "$PSScriptRoot/native_host.ps1" }
    $call=@('-run=pythonscript',"-script=$PSScriptRoot/$Stage.py")
    if ($Stage -eq 'tailoring') {
        $call=@('-run=ArmorSetAudit',"-Output=$env:PG_REVIEW/$Version/tailor.txt")
    }
    Write-Output $log
    & $exe $hostpath /Engine/Maps/Entry @call @mode -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoPythonPipInstall -NoCrashDialog "-ini:Engine:[/Script/Engine.AnimationSettings]:bTickAnimationOnSkeletalMeshInit=True" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" "-abslog=$log" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'WARD_|FOLIO_AUDIT|LogTemp: Error|Traceback|Python: Error|Fatal error|Module.*missing'){Write-Output $_}}
    if($LASTEXITCODE){throw "Commandlet stopped. See $log"}
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
