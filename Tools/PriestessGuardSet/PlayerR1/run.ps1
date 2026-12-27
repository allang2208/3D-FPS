param([ValidateSet('wear','waist')][string]$Stage='wear')
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$env:PG_PROJECT=$p
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$batch="$env:FPS_ART_PRODUCTION/PriestessGuardSet20261222/PlayerR1"
$exe=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [System.Threading.AbandonedMutexException] {$held=$true}
    if(Get-Process -Name UnrealEditor,UnrealBuildTool,LiveCodingConsole,link -ErrorAction SilentlyContinue){throw 'Editor or native build active'}
    if($Stage -eq 'wear'){
        & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" "$PSScriptRoot/publish_r9.py"
        if($LASTEXITCODE){throw 'Could not promote split R9 meshes'}
    }
    $log="$batch/${Stage}_$(Get-Date -Format yyyyMMdd_HHmmss).log"
    Write-Output $log
    & $exe "$p/FPSGAME.uproject" -run=pythonscript "-script=$PSScriptRoot/$Stage.py" -nullrhi -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoShaderCompile -NoPythonPipInstall "-abslog=$log" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'PG_PLAYER|Traceback|Python: Error|Fatal error|Module.*missing|Error: .*PG_'){Write-Output $_}}
    if($LASTEXITCODE){throw "Authoring stopped. See $log"}
} finally {
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
