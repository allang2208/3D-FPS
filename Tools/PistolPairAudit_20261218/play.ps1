param([string]$Revision="before",[switch]$Snapshot)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $root 'Work/PistolPairAudit_20261218'
$editor='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(5))}catch [Threading.AbandonedMutexException]{$held=$true}
    if(!$held){throw 'Another UE batch is active'}
    $hostFile=if($Snapshot){"$work/PlaybackHost/FPSGAME.uproject"}else{"$root/FPSGAME.uproject"}
    $argsUE=@($hostFile,'-run=ShotgunAttachmentAudit','-PistolBody','-PairPlayback',
        '-unattended','-nop4','-nosplash','-nullrhi','-nosound','-nosave','-NoLiveCoding','-noautosave',
        '-NoTurnkey','-NoAutoSDK','-Multiprocess','-NoAssetRegistryCacheWrite','-NoCrashDialog',
        "-Output=$work/$Revision.json","-abslog=$work/$Revision.log")
    if($Revision -ne 'before'){$argsUE+='-PairStow'}
    & $editor @argsUE *> "$work/$Revision.console.log"
    $rc=$LASTEXITCODE
    Get-Content "$work/$Revision.log" -Tail 15 |ForEach-Object {$_.Substring(0,[Math]::Min(160,$_.Length))}
    Select-String -LiteralPath "$work/$Revision.log" -Pattern 'PISTOL_BODY_COMPLETE|PISTOL_BODY FAIL|Fatal error:' |Select-Object -First 12|ForEach-Object {$_.Line}
    exit $rc
} finally { if($held){$gate.ReleaseMutex()};$gate.Dispose() }
