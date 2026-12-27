param([string]$Stage,[string]$Version='Before',[string]$Filter='all',[switch]$Init,[switch]$Render)
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../../..").Path
$env:PG_PROJECT=$p
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PG_REVIEW='F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry'
$env:WARD_FILTER=$Filter
$env:PG_REVIEW_PASS=$Version
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$exe=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
# Offscreen UE may require several GB of committed memory during shader and groom loading.
# Hold no editor mutex while waiting on page-file pressure.
if($Render -and $Stage -eq 'contact_views' -and $Version -eq 'Contact27'){
    while((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory * 1KB -lt 12GB){
        Start-Sleep -Seconds 30
    }
}
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [System.Threading.AbandonedMutexException] {$held=$true}
    New-Item -ItemType Directory -Path "$env:PG_REVIEW/$Version" -Force | Out-Null
    $log="$env:PG_REVIEW/${Version}_${Stage}_$(Get-Date -Format yyyyMMdd_HHmmss).log"
    $mode=@('-NullRHI','-NoShaderCompile')
    if($Render){$mode=@('-RenderOffscreen','-AllowCommandletRendering','-d3d12')}
    if($Stage -eq 'still'){$mode+=@('-NoRayTracing')}
    $hostpath="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry/NativeHost/FPSGAME.uproject"
    if($Stage -in 'hand_views','hand_pair' -and $Version -eq 'Hand27After'){
        $hostpath="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry/Hand27/Viewer/FPSGAME.uproject"
    }
    $cache=Join-Path (Split-Path $env:FPS_ART_PRODUCTION) 'Caches/DerivedDataCache'
    if ($Init) { & "$PSScriptRoot/native_host.ps1" }
    $call=@('-run=pythonscript',"-script=$PSScriptRoot/$Stage.py")
    if ($Stage -eq 'contact') {
        $call=@('-run=BackpackCapacityAudit','-ContactOnly','-GravityCheck',"-ReportDir=$env:PG_REVIEW/$Version")
    }
    if ($Stage -eq 'lifecycle') {
        $call=@('-run=BackpackCapacityAudit','-LifecycleOnly',"-ReportDir=$env:PG_REVIEW/$Version")
    }
    if ($Stage -eq 'capacity') {
        $call=@('-run=BackpackCapacityAudit','-SyntheticOnly',"-ReportDir=$env:PG_REVIEW/$Version")
    }
    if ($Stage -eq 'tailoring') {
        $call=@('-run=ArmorSetAudit',"-Output=$env:PG_REVIEW/$Version/tailor.txt")
    }
    Write-Output $log
    & $exe $hostpath /Engine/Maps/Entry @call @mode -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoPythonPipInstall -NoCrashDialog "-ini:Engine:[/Script/Engine.AnimationSettings]:bTickAnimationOnSkeletalMeshInit=True" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" "-abslog=$log" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'CARRY_|BACKPACK_CONTACT_NATIVE|WARD_|FOLIO_AUDIT|LogTemp: Error|Traceback|Python: Error|Fatal error|Module.*missing'){Write-Output $_}}
    if($LASTEXITCODE){throw "Commandlet stopped. See $log"}
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
