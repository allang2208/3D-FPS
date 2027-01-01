[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$From,
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$To,
    [string]$Root = 'F:\FPSGAMEData\Builds\QA',
    [string]$Cache = 'F:\FPSGAMEData\Caches\Authoring\FPSQA'
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
if ($From -ge $To) { throw 'A patch must target a newer build.' }
$source = Get-QABuildRoot $Root $From
$target = Get-QABuildRoot $Root $To
$label = (Get-QALabel $From) + '_to_' + (Get-QALabel $To)
$publish = Get-QAPath $Root "Patches/$label"
if (Test-Path -LiteralPath $publish) { throw "Existing patch: $publish" }
$tools = Get-QATools $Cache
$diff = Join-Path $tools 'hdiffz.exe'
$key = Get-QASigner $Root
try {
    $beforePath = Get-QAPath $source 'version.json'
    $afterPath = Get-QAPath $target 'version.json'
    $before = Read-QAVersion $beforePath $key
    $after = Read-QAVersion $afterPath $key
    if ($before.Number -ne $From -or $after.Number -ne $To) { throw 'Build number mismatch.' }
    $plan = @(Get-QAChanges $before $after)
    [long]$largest = 0
    foreach ($change in $plan) {
        if ($change.After) {
            $largest = [Math]::Max($largest,[long]$change.After.Size)
        }
    }
    Assert-QARoom $Root ($largest + 32MB)
    if ((Get-QABootstrapHash $source) -ne $before.BootstrapHash -or (Get-QABootstrapHash $target) -ne $after.BootstrapHash) {
        throw 'The updater or publisher changed. Distribute a new baseline.'
    }
    Assert-QAInstalled $source $before
    Assert-QAInstalled $target $after
    $work = New-QAWorkDir $Root $label
    $blobs = [Collections.Generic.List[object]]::new()
    [long]$bytes = 0
    [long]$scratch = 0
    foreach ($change in $plan) {
        if (!$change.After) { continue } # obsolete names are derived only from signed inventories
        Assert-QARoom $Root ($change.After.Size + 32MB)
        $dst = Get-QAPath $target $change.Path
        $blob = Join-Path $work ("{0}.bin" -f $change.Index)
        $mode = 'full'
        if ($change.Before -and $change.Before.Size -gt 0 -and $change.After.Size -gt 64KB) {
            $src = Get-QAPath $source $change.Path
            # Single-file streaming delta. Never ask the native tool to interpret a directory tree.
            & $diff '-s-256' '-c-zstd-5' $src $dst $blob
            if ($LASTEXITCODE -ne 0) { throw "hdiffz failed for $($change.Path)" }
            if ([IO.FileInfo]::new($blob).Length -lt $change.After.Size) { $mode = 'delta' }
            else { [IO.File]::Delete($blob) }
        }
        if ($mode -eq 'full') { [IO.File]::Copy($dst,$blob) }
        $hash = Get-QAHash $blob
        if ($mode -eq 'full' -and $hash -ne $change.After.Hash) { throw 'Build changed while preparing patch.' }
        $size = [IO.FileInfo]::new($blob).Length
        $blobs.Add([ordered]@{ Index=$change.Index; Mode=$mode; Hash=$hash; Size=$size })
        $bytes += $size
        $scratch += $change.After.Size
    }
    [IO.File]::Copy($afterPath,"$work/version.json")
    $doc = [ordered]@{
        Product='FPSGAME-Win64-QA'; Format=1; Kind='Patch'; Label=$label
        Source=(Get-QAHash $beforePath); Target=(Get-QAHash "$work/version.json")
        From=$before.Number; To=$after.Number; Blobs=$blobs.ToArray()
        DownloadBytes=$bytes; RebuildBytes=$scratch
    }
    Write-QASigned "$work/patch.json" $key $doc
    # Seal only a complete patch. Reconstruct each delta in private work space,
    # never in either release, and compare against the exact target manifest.
    Assert-QARoom $Root ($largest + 32MB)
    $signed = Read-QASigned "$work/patch.json" $key 'Patch'
    Assert-QAHash $beforePath $signed.Source
    Assert-QAHash "$work/version.json" $signed.Target
    $verified = 0
    foreach ($b in $signed.Blobs) {
        $op = $plan[[int]$b.Index]
        $input = Get-QAPath $work ("{0}.bin" -f $b.Index)
        Assert-QAHash $input $b.Hash
        if ($b.Mode -eq 'delta') {
            $old = Get-QAPath $source $op.Path
            $check = Get-QAPath $work ("{0}.rebuild" -f $b.Index)
            & "$tools/hpatchz.exe" $old $input $check
            if ($LASTEXITCODE -ne 0) { throw "Unusable delta for $($op.Path)" }
            Assert-QAHash $check $op.After.Hash
            [IO.File]::Delete($check)
        } elseif ($b.Mode -eq 'full') {
            Assert-QAHash $input $op.After.Hash
        } else { throw 'Invalid payload mode.' }
        $verified++
    }
    if ($verified -ne @($plan | Where-Object { $_.After }).Count) { throw 'Patch is incomplete.' }
    Write-Output "Verified $verified reconstructed files against the signed destination."
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($publish))
    [IO.Directory]::Move($work,$publish)
    Write-Output ("{0} | {1} changes | payload {2:N2} MiB | space for reconstruction {3:N2} MiB" -f $publish,$plan.Count,($bytes/1MB),($scratch/1MB))
} finally { $key.Dispose() }
