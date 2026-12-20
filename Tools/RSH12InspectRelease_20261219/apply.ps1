$ErrorActionPreference='Stop'
$root=[System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$name=Split-Path $PSScriptRoot -Leaf
$job=Join-Path $root "Work/$name"
$script=Join-Path $PSScriptRoot 'save_ue.py'
$editor=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'"|Where-Object {$_.CommandLine -match 'FPSGAME\.uproject'}
if($editor){
    & "$root/Tools/AssetPipeline/mcp_call_codex.ps1" -PythonScript $script -QueueWaitSeconds 110 -OutputFile "$job/live.txt" -MaxOutputChars 850
    exit $LASTEXITCODE
}
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(8))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'UE batch busy'}
    $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"|Where-Object {$_.CommandLine -match 'FPSGAME\.uproject'}
    if($busy | Where-Object {$_.Name -eq 'UnrealEditor.exe' -or $_.CommandLine -match 'RSH12|RSHInspect|DA_RSH'}){throw 'A live editor or a writer for this profile is active'}
    $argsUE=@("$root/FPSGAME.uproject",'-run=pythonscript',"-script=$script",'-unattended','-nop4','-nosound','-NoLiveCoding','-nosplash','-NoAutoSave','-NoCrashDialog','-NoAssetRegistryCacheWrite','-Multiprocess','-NoAutoSDK','-NoTurnkey','-nullrhi','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',"-abslog=$job/save.log")
    & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @argsUE *> "$job/save_console.log"
    $rc=$LASTEXITCODE
    Select-String -Path "$job/save.log" -Pattern 'RSH_RELEASE_|LogPython: Error:' |Select-Object -Last 12|ForEach-Object {$_.Line}
    exit $rc
} finally {
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
