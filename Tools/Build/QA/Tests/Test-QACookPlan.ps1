# Simulated UE receipts only. Never calls the package task.
param([Parameter(Mandatory)][string]$Plan,[Parameter(Mandatory)][string]$Output)
$ErrorActionPreference='Stop'
. "$PSScriptRoot/../CookScope.ps1"
$label=[guid]::NewGuid().ToString('N')
$rows=[IO.File]::ReadAllLines($Plan)
$pins=@($rows | Where-Object { $_.StartsWith('+') } | ForEach-Object { $_.Substring(1) })
$omitted=@($rows | Where-Object { $_.StartsWith('-') } | ForEach-Object { $_.Split([char]9)[1] })
if (!$pins.Count -or !$omitted.Count -or (Test-Path -LiteralPath $Output)) { throw 'Use a complete plan and a fresh output directory.' }
$encoding=[Text.UTF8Encoding]::new($false)
foreach ($case in @('approved','restored','missing','unapproved','stale')) {
    $folder=Join-Path $Output $case
    [void][IO.Directory]::CreateDirectory($folder)
    $stamp=$label
    $applied=$omitted
    $refs=$pins
    switch ($case) {
        'restored' { $refs=$pins+@($omitted[0]); $applied=$omitted[1..($omitted.Count-1)] }
        'missing' { $refs=$pins[1..($pins.Count-1)] }
        'unapproved' { $applied=$omitted+@('/Game/DoNotRemove') }
        'stale' { $stamp='different-run' }
    }
    [IO.File]::WriteAllLines("$folder/plan.txt",$rows,$encoding)
    [IO.File]::WriteAllLines("$folder/applied.txt",([string[]](@("# $stamp")+$applied)),$encoding)
    [IO.File]::WriteAllLines("$folder/ReferencedSet.txt",[string[]]$refs,$encoding)
    $errorText=''
    try { Confirm-FpsQACookScope $folder $label } catch { $errorText=$_.Exception.Message }
    if ($case -in 'approved','restored') {
        if ($errorText) { throw $errorText }
        $summary=Get-Content -Raw -LiteralPath "$folder/scope-summary.json" | ConvertFrom-Json
        if ($summary.required -ne $pins.Count -or $summary.absent_from_referenced_set -ne $applied.Count) { throw 'Incorrect summary.' }
    } elseif ($case -eq 'stale') {
        if ($errorText -notlike 'Mismatched QA cook scope*') { throw 'Stale receipt accepted.' }
    } elseif ($errorText -notlike 'Missing dynamic packages*') { throw "Failed to block $case." }
    Write-Output "PASS $case"
}
