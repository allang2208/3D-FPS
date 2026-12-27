$ErrorActionPreference='Stop'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
    if(Get-Process UnrealEditor -ErrorAction SilentlyContinue){throw 'Editor in use'}
    python "$PSScriptRoot/close_lining.py" apply
    if($LASTEXITCODE){throw 'Liner audit rejected'}
    & "$PSScriptRoot/batch.ps1" close_liner_final Close27
    if($LASTEXITCODE){throw 'Liner readback'}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
python "$PSScriptRoot/close_report.py"
if($LASTEXITCODE){throw 'Summarize final assets'}
