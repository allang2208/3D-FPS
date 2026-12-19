param([string]$Pass='hands')
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $root "Work/PistolNetCloseout_20261219/$Pass"
New-Item -Force -ItemType Directory -Path $work |Out-Null
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(4))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'Editor bridge busy'}
    if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine -match 'D:[\\/]FPS3D[\\/]FPSGAME[\\/]FPSGAME.uproject'}){throw 'Project busy'}
    $params=@("$root/FPSGAME.uproject",'-run=ShotgunAttachmentAudit','-ThirdPersonIdleAndGloves','-Mode=gloves','-Body=both','-PistolHands',"-OutDir=$work",'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoLiveCoding',"-abslog=$work/ue.log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-nullrhi')
    & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @params *> "$work/console.log"
    $rc=$LASTEXITCODE
    Select-String -LiteralPath "$work/ue.log" -Pattern 'TP_IDLE_AND_GLOVES_AUDIT_DONE|Fatal error:|LogTemp: Error:'|Select-Object -Last 6|ForEach-Object {$_.Line.Substring(0,[Math]::Min(175,$_.Line.Length))}
    exit $rc
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
