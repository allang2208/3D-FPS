# Explicit package operation. Run only when a playable QA build has been requested.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$Number,
    [ValidateRange(1,2147483647)][int]$Protocol = 1,
    [ValidateRange(1,2147483647)][int]$SaveFamily = 1,
    [string]$Root = 'F:\FPSGAMEData\Builds\QA',
    [string]$Cache = 'F:\FPSGAMEData\Caches\Authoring\FPSQA',
    [string]$EngineRoot = 'E:\Program Files (x86)\UE_5.8',
    [ValidateRange(0,999999)][int]$CodeFrom = 0,
    [ValidateRange(0,999999)][int]$ReuseFrom = 0,
    [switch]$LocalCandidate,
    [string]$Review = '',
    [switch]$WaitForEditor
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
. "$PSScriptRoot/RuntimeMaps.ps1"
if ($ReuseFrom -ge $Number -or ($CodeFrom -and $ReuseFrom)) { throw 'Choose a single earlier baseline.' }
if (($CodeFrom -gt 0) -ne [bool]$Review -or $CodeFrom -ge $Number) {
    throw 'Fast builds require an earlier signed -CodeFrom and an explicit -Review JSON together.'
}
$label = Get-QALabel $Number
$activeVersion = Get-QACurrentVersion $Root
if ($LocalCandidate -and (!$activeVersion -or $ReuseFrom -ne $activeVersion.Number)) {
    throw 'Local update must select the currently installed release.'
}
if ($activeVersion -and $Number -le $activeVersion.Number) {
    throw "Already active or retired QA number: $label. Use a higher number."
}
$publish = Get-QAPath $Root $label
if (Test-Path -LiteralPath $publish) { throw "QA number already published: $label" }
$work = New-QAWorkDir $Root $label
$tools = Get-QATools $Cache
$key = Get-QASigner $Root -FirstBuild:($Number -eq 1)
$prior = $null
try {
    # Each route owns exactly one V4.2 Package ticket.
    if ($CodeFrom) {
        $baseGame = Get-QABuildRoot $Root $CodeFrom
        $prior = Read-QAVersion (Get-QAPath $baseGame 'version.json') $key
        if ($prior.Number -ne $CodeFrom -or $prior.SaveFamily -ne $SaveFamily -or $prior.Protocol -ne $Protocol) {
            throw 'Code-only releases must use the original network protocol and save family.'
        }
        $reviewPath = (Get-Item -LiteralPath $Review -ErrorAction Stop).FullName
        & {
            Set-StrictMode -Off
            & "$PSScriptRoot/Package-CodeOnly.ps1" -Base $prior -Signer $key -ReviewFile $reviewPath -Output $work -Profile $label -BuildRoot $Root -Engine $EngineRoot -WaitForEditor:$WaitForEditor
        }
    } else {
        if ($ReuseFrom) {
            $old = Get-QABuildRoot $Root $ReuseFrom
            $prior = Read-QAVersion (Get-QAPath $old 'version.json') $key
            if ($prior.Number -ne $ReuseFrom) { throw 'Incorrect reuse baseline.' }
        }
        & {
            # The shared scheduler must run with its own PowerShell settings.
            Set-StrictMode -Off
            $global:LASTEXITCODE = 0
            & "$PSScriptRoot/../Build-Package.ps1" -FriendQA -QAReuseFrom $ReuseFrom -QALocalCandidate:$LocalCandidate -EngineRoot $EngineRoot -Configuration Development -Profile $label -ArchiveDir $work -WaitForEditor:$WaitForEditor
            if (!$? -or $LASTEXITCODE -ne 0) { throw "UAT failed for $label. Unpublished files: $work" }
        }
    }

    Complete-QARelease -Root $Root -EngineRoot $EngineRoot -Number $Number -Protocol $Protocol -SaveFamily $SaveFamily `
        -work $work -tools $tools -key $key -prior $prior -ReuseFrom $ReuseFrom -CodeFrom $CodeFrom -LocalCandidate ([bool]$LocalCandidate)
} finally { $key.Dispose() }
