param(
    [Parameter(Mandatory=$true)][string]$Stage,
    [string]$StageOut='F:\FPSGAMEData\ArtProduction\WarhammerThirdPersonCombo20261128\V20',
    [int]$QueueWaitSeconds=900
)
$ErrorActionPreference='Stop'
$projectRoot='D:\FPS3D\FPSGAME'
$stageOut=$StageOut
New-Item -ItemType Directory -Force -Path $stageOut | Out-Null
$scriptPath=Join-Path $PSScriptRoot ($Stage+'.py')
if(-not (Test-Path -LiteralPath $scriptPath)){
    throw "Missing stage script: $scriptPath"
}
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
$prevSdk=$env:UE_SKIP_UBT_SDK_SETUP
try {
    $held=$gate.WaitOne([TimeSpan]::FromSeconds($QueueWaitSeconds))
    if(-not $held){throw 'UE asset batch mutex is busy; no operation sent.'}
    if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'"){
        & (Join-Path $projectRoot 'Tools/AssetPipeline/mcp_call_codex.ps1') `
            -PythonScript $scriptPath -QueueWaitSeconds 0 `
            -OutputFile (Join-Path $stageOut ($Stage+'-bridge-'+(Get-Date -Format 'HHmmssfff')+'.log')) `
            -MaxOutputChars 8000
        exit $LASTEXITCODE
    }
    $env:UE_SKIP_UBT_SDK_SETUP='1'
    $engineLog=Join-Path $stageOut ($Stage+'-engine.log')
    $consoleLog=Join-Path $stageOut ($Stage+'-console.log')
    & 'E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' `
        (Join-Path $projectRoot 'FPSGAME.uproject') '-run=pythonscript' ('-script='+$scriptPath) `
        -unattended -nop4 -nosplash -nullrhi -nosound -NoShaderCompile `
        '-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False' `
        ('-abslog='+$engineLog) -stdout -FullStdOutLogOutput *> $consoleLog
    $code=$LASTEXITCODE
    @{exit_code=$code;engine_log=$engineLog;console_log=$consoleLog;finished=(Get-Date).ToString('s')} |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stageOut ($Stage+'-commandlet.json')) -Encoding utf8
    Get-Content -LiteralPath $consoleLog -Tail 20
    exit $code
} finally {
    $env:UE_SKIP_UBT_SDK_SETUP=$prevSdk
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
