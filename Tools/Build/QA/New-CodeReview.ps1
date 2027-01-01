# Print and freeze the actual candidate set. Does not build or grant package approval.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateRange(1,999999)][int]$From,
    [Parameter(Mandatory)][string]$OutFile,
    [Parameter(Mandatory)][string]$Reason,
    [string]$Root='F:\FPSGAMEData\Builds\QA',
    [string]$EngineRoot='E:\Program Files (x86)\UE_5.8'
)
. "$PSScriptRoot/Authoring.ps1"
. "$PSScriptRoot/CodeInputs.ps1"
$out=[IO.Path]::GetFullPath($OutFile)
if ([string]::IsNullOrWhiteSpace($Reason) -or (Test-Path -LiteralPath $out)) { throw 'Provide a reason and a new review path.' }
$key=Get-QAPublicKey (Get-QAPath $Root 'Publisher.xml')
try { $baseline=Read-QAInputReceipt $key $Root (Get-QALabel $From) }
finally { $key.Dispose() }
$before=Get-Content -LiteralPath "$baseline/code-inputs.json" -Raw|ConvertFrom-Json
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($out))
Save-QAInputs $EngineRoot "$out.snapshot"
$after=Get-Content -LiteralPath "$out.snapshot" -Raw|ConvertFrom-Json
$files=@($before.cpp.PSObject.Properties.Name)
if ($before.fixed -ne $after.fixed -or $files.Count -ne @($after.cpp.PSObject.Properties.Name).Count) {
    throw 'Non-implementation inputs changed. Use a full build with -ReuseFrom.'
}
$changes=[ordered]@{}
foreach ($name in $files) {
    $old=$before.cpp.PSObject.Properties[$name]
    $new=$after.cpp.PSObject.Properties[$name]
    if (!$new -or $new.Name -cne $name -or $old.Value[1] -ne $new.Value[1]) {
        throw "Changed membership or guarded route in $name. Use -ReuseFrom."
    }
    if ($old.Value[0] -ne $new.Value[0]) {
        $changes[$name]=[ordered]@{before=$old.Value[0];after=$new.Value[0]}
        Write-Output $name
    }
}
if (!$changes.Count) { throw 'No changed implementation files.' }
$json=[ordered]@{from=$From;reason=$Reason;changes=$changes}|ConvertTo-Json -Depth 5
$stream=[IO.File]::Open($out,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try { $buf=$qaUtf8.GetBytes($json); $stream.Write($buf,0,$buf.Length) }
finally { $stream.Dispose() }
Write-Output "Review these $($changes.Count) source diffs for runtime compatibility before passing -Review $out."
