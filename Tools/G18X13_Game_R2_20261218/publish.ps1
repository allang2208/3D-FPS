$ErrorActionPreference='Stop'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try { $held=$gate.WaitOne([TimeSpan]::FromMinutes(5)) } catch [Threading.AbandonedMutexException] { $held=$true }
    if (!$held) {throw 'UE bridge busy'}
    # Only create absent X13 packages. Never replace a loaded UE asset.
    # publish.py checks hashes on repeat publication and conditionally inserts the new JSON keys.
    & 'python.exe' -B -X utf8 "$PSScriptRoot/publish.py"
    if ($LASTEXITCODE -ne 0) {throw 'Publication interrupted'}
} finally {
    if ($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
