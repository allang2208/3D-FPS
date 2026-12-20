param([switch]$RestoreFinish12)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne([TimeSpan]::FromMinutes(15))}catch [Threading.AbandonedMutexException]{$held=$true;throw 'Previous bridge call abandoned. Check the S12K state before proceeding.'}
    if(!$held){throw 'Bridge still busy'}
    $active=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"|Where-Object {
        !$_.CommandLine -or $_.CommandLine.Replace('/','\').Contains("$root\FPSGAME.uproject",[StringComparison]::OrdinalIgnoreCase)
    }
    if($active){throw 'Main editor open, use apply.py through the bridge.'}
    $opts=@('-3.11','-B',"$PSScriptRoot/publish_closed.py")
    if($RestoreFinish12){$opts+='--restore-finish12'}
    & py @opts
    if($LASTEXITCODE){throw 'Cover transfer incomplete'}
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
