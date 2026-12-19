$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$job=Join-Path $root 'Work/PistolPairAudit_20261218'
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$log=Join-Path $job "object-build-$stamp.log"
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(4))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'UE batch still active'}
    if(!(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" | Where-Object {$_.CommandLine -match 'FPSGAME\.uproject'})){Write-Output 'Full build owns this task';return}
    if(Get-CimInstance Win32_Process -Filter "Name='dotnet.exe' OR Name='UnrealBuildTool.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine -match 'UnrealBuildTool|FPSGAME\.uproject' }){Write-Output 'Build queue busy';return}
    & 'E:/Program Files (x86)/UE_5.8/Engine/Build/BatchFiles/Build.bat' FPSGAMEEditor Win64 Development "-Project=$root/FPSGAME.uproject" -NoLink -NoHotReload -NoHotReloadFromIDE -MaxParallelActions=5 *> $log
    $rc=$LASTEXITCODE
    @{target='FPSGAMEEditor';link=$false;log=$log;exit=$rc}|ConvertTo-Json| Set-Content -LiteralPath "$job/compile_receipt.json" -Encoding utf8
    Get-Content $log -Tail 8 |ForEach-Object {$_.Substring(0,[Math]::Min(200,$_.Length))}
    exit $rc
} finally {
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
