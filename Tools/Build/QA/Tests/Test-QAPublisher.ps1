# Isolate the CSP container. Never access the team's release key or signing folder.
param([Parameter(Mandatory)][string]$Sandbox)
$ErrorActionPreference='Stop'
$test = Join-Path $Sandbox ('publisher-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($test)
$code=[IO.File]::ReadAllText("$PSScriptRoot/../Authoring.ps1")
$name = 'FPSGAME-QA-Simulation-' + [guid]::NewGuid().ToString('N')
$code = $code.Replace('FPSGAME-FriendQA-Publisher-v1',$name)
if (!$code.Contains($name)) { throw 'Publisher isolation failed.' }
[IO.File]::WriteAllText("$test/Authoring.ps1",$code)
[IO.File]::Copy("$PSScriptRoot/../Common.ps1","$test/Common.ps1")
. "$test/Authoring.ps1"
$rsa = Get-QASigner $test -FirstBuild
try {
    $doc=[ordered]@{Product='FPSGAME-Win64-QA';Format=1;Kind='Demo';Label='Simulation'}
    Write-QASigned "$test/first.json" $rsa $doc
    $env:QA_SIMULATED_CSP = $test
    $child=@'
$ErrorActionPreference='Stop'
$dir=$env:QA_SIMULATED_CSP
. "$dir/Authoring.ps1"
$key=Get-QASigner $dir
try {
    $first=Read-QASigned "$dir/first.json" $key 'Demo'
    Write-QASigned "$dir/next.json" $key $first
} finally { $key.Dispose() }
'@
    & "$env:SystemRoot/System32/WindowsPowerShell/v1.0/powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -Command $child
    if ($LASTEXITCODE -ne 0) { throw 'Reopen and sign from Windows PowerShell failed.' }
    $pub=Get-QAPublicKey "$test/Publisher.xml"
    try {
        if ((Read-QASigned "$test/next.json" $pub 'Demo').Label -ne 'Simulation') { throw 'Signature check failed.' }
        Write-Host 'PASS named key creation, reopen in Windows PowerShell, second signature and public verification'
    } finally { $pub.Dispose() }
} finally {
    $rsa.PersistKeyInCsp=$false
    $rsa.Dispose()
}
