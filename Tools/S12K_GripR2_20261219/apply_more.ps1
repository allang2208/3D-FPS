$ErrorActionPreference='Stop'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
 try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
 & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" -B "$PSScriptRoot/apply_more.py"
 if($LASTEXITCODE){throw 'S12K install incomplete'}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
