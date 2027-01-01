# One-time adoption for the original signed release, before the first source edit.
[CmdletBinding()]
param([string]$Root='F:\FPSGAMEData\Builds\QA',[string]$EngineRoot='E:\Program Files (x86)\UE_5.8')
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
$label = 'QA_000001'
$project = [IO.Path]::GetFullPath("$PSScriptRoot/../../..")
$dest = Get-QAPath $Root "CodeBases/$label"
if (Test-Path -LiteralPath $dest) { throw 'This adoption has already been sealed.' }
$game = Get-QABuildRoot $Root 1
$evidence = Get-QAPath $Root "$label/Evidence"
$key = Get-QASigner $Root
try {
    Assert-QAHash "$game/version.json" '8191dcbb146b7b36add418a7d71d31154cfbcb513f23e3f55f33797862801326'
    $ver = Read-QAVersion "$game/version.json" $key
    Assert-QAIdentity $game $ver
    $exe = @($ver.Files | Where-Object Path -eq 'FPSGAME/Binaries/Win64/FPSGAME.exe')
    if ($exe.Count -ne 1) { throw 'Invalid QA executable' }
    Assert-QAHash "$project/Binaries/Win64/FPSGAME.exe" $exe[0].Hash
    Assert-QAHash "$evidence/FPSGAME.target" '58E6CFF16BB47DAF46F12FA59BFC2613BAE345503A97B4F49749EC19F25C7276'
    Assert-QAHash "$project/Binaries/Win64/FPSGAME.target" (Get-QAHash "$evidence/FPSGAME.target")
    $folder = New-QAWorkDir $Root 'InputBaseline'
    $cutoff = Get-QAPath $evidence 'inputs.json'
    if ([IO.File]::GetLastWriteTimeUtc($cutoff) -gt [datetime]::Parse('2026-12-31T14:07:43Z').ToUniversalTime()) {
        throw 'QA_000001 original pre-build timestamp required.'
    }
    Save-QAInputs $EngineRoot "$folder/code-inputs.json" -Cutoff $cutoff
    Write-QAInputReceipt $key $label $folder $evidence "$game/version.json"
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
    [IO.Directory]::Move($folder,$dest)
    Write-Output "Bound $label to unmodified local inputs: $dest"
} finally { $key.Dispose() }
