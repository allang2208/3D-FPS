$ErrorActionPreference='Stop'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try { $held=$gate.WaitOne([TimeSpan]::FromMinutes(5)) } catch [Threading.AbandonedMutexException] { $held=$true }
    if (!$held) {throw 'UE bridge busy'}
    $owners=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object { !$_.CommandLine -or $_.CommandLine -match 'FPSGAME\.uproject|\sFPSGAME(\s|$)' }
    if ($owners) { throw 'FPSGAME is open. Animation publication deferred.' }
    & 'python.exe' -B -X utf8 "$PSScriptRoot/publish.py"
    if ($LASTEXITCODE -ne 0) {throw 'Publication interrupted'}
} finally {
    if ($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
