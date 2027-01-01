# One explicit local release. Build-QA owns the exclusive queue ticket.
# A stopped build, archive or switch is never automatically replayed.
[CmdletBinding()]
param(
    [ValidateRange(0,999999)][int]$Number=0,
    [string]$Root='F:\FPSGAMEData\Builds\QA',
    [string]$ArchiveRoot=('Y:\'+[char]0x5907+[char]0x4efd+'\FPSGAME_QA_History'),
    [string]$EngineRoot='E:\Program Files (x86)\UE_5.8',
    [string]$Cache='F:\FPSGAMEData\Caches\Authoring\FPSQA',
    [ValidateRange(0,1440)][int]$WaitForPlayMinutes=180,
    [switch]$PreserveOpenFolders,
    [switch]$WaitForEditor
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
# The publisher lock is separate from the UE queue and from QA.session.
# It prevents two requests from preparing different candidates for one Current.
$publishLock=[IO.File]::Open((Get-QAPath $Root '.publish.lock'),[IO.FileMode]::OpenOrCreate,
    [IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
try {
    $leftovers=@(Get-ChildItem -LiteralPath $Root -Directory -Force | Where-Object Name -Match '^QA_\d{6}$')
    $scratch=Get-QAPath $Root '.work'
    if ([IO.Directory]::Exists($scratch)) {
        $leftovers+=@(Get-ChildItem -LiteralPath $scratch -Directory -Force | Where-Object {
            $_.Name -match '^(Previous-)?QA_\d{6}-[0-9a-f]{32}$' -and
            ([IO.File]::Exists((Join-Path $_.FullName 'Windows/FPSGAME.exe')) -or
             [IO.Directory]::Exists((Join-Path $_.FullName 'Windows/FPSGAME/Content/Paks')))
        })
    }
    if ($leftovers.Count) {
        throw ('Existing QA payloads. Inspect the prior release or finish its retirement before building: ' + ($leftovers.FullName -join ', '))
    }
$previous=Get-QACurrentVersion $Root
if (!$previous) { throw 'No signed local baseline. Use initial release setup first.' }
if (!$Number) { $Number=[int]$previous.Number + 1 }
if ($Number -le $previous.Number) { throw 'Only forward local releases are allowed.' }
$label=Get-QALabel $Number
foreach ($location in @($Root,$ArchiveRoot)) {
    if (Test-Path -LiteralPath (Get-QAPath $location $label)) {
        throw "Existing candidate or archive $label. Resume the unfinished step rather than rebuilding."
    }
}
$key=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml')
try {
    $receipt=Read-QASigned (Get-QAPath $ArchiveRoot "$($previous.Label)/archive.json") $key 'Archive'
    if ($receipt.Label -ne $previous.Label) { throw 'Unrecognized current archive.' }
    Assert-QAHash (Get-QAPath $Root 'Current/Windows/version.json') $receipt.Manifest
    $full=if ($receipt.SharedCount -gt 0) { $receipt.ReferenceHint } else { Get-QAPath $ArchiveRoot "$($previous.Label)/Payload" }
    $base=Get-QAPath $full 'Windows/version.json'
    if ($receipt.SharedCount -gt 0) { Assert-QAHash $base $receipt.ReferenceHash }
    else { Assert-QAHash $base $receipt.Manifest }
    $null=Read-QAVersion $base $key
} finally { $key.Dispose() }
Assert-QARotationRoom $Root ([long]($previous.Files|Measure-Object Size -Sum).Sum+512MB) $previous
$run=[IO.Path]::GetFullPath("$PSScriptRoot/../../../Work/QACodeBuild/$label-$([guid]::NewGuid().ToString('N'))")
$tempBefore=$env:TEMP
$tmpBefore=$env:TMP
try {
    $tmp=[IO.Directory]::CreateDirectory((Join-Path $run 'Temp'))
    $env:TEMP=$tmp.FullName
    $env:TMP=$tmp.FullName
    # Each official entry obtains and releases its own queue ticket. Do not
    # keep a queue lease while waiting for another target to be built.
    & {
        Set-StrictMode -Off
        & "$PSScriptRoot/../Build-Editor.ps1" -WaitForEditor:$WaitForEditor -ReceiptPath "$run/Editor.json"
    }
    $editor=Get-Content -LiteralPath "$run/Editor.json" -Raw|ConvertFrom-Json
    if ($editor.ExitCode -ne 0) { throw "Editor unavailable. See $run/Editor.json" }
    & "$PSScriptRoot/Build-QA.ps1" -Number $Number -ReuseFrom $previous.Number -LocalCandidate -Protocol $previous.Protocol -SaveFamily $previous.SaveFamily -Root $Root -Cache $Cache -EngineRoot $EngineRoot -WaitForEditor:$WaitForEditor
} finally {
    $env:TEMP=$tempBefore
    $env:TMP=$tmpBefore
}
if (!(Test-Path -LiteralPath (Get-QAPath $Root "$label/Windows/version.json"))) { throw 'No signed local candidate.' }
& "$PSScriptRoot/Archive-QA.ps1" -Number $Number -Root $Root -ArchiveRoot $ArchiveRoot -BasePackage $full
& "$PSScriptRoot/Set-QACurrent.ps1" -Number $Number -Root $Root -ArchiveRoot $ArchiveRoot -Promote -PreserveOpenFolders:$PreserveOpenFolders -WaitForPlayMinutes $WaitForPlayMinutes
Write-Output 'Retain the rollback directory until the verified manual retirement step.'
} finally {
    $publishLock.Dispose()
}
