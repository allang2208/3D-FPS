# Only the approved F edition can be published. Keep the historical E script separate.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('original','release','after')][string]$Step)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$prior=$env:FERRO_LOG
try {
    $file=if ($Step -eq 'release') {'release.py'} else {$env:FERRO_LOG=$Step; 'counts.py'}
    $dir=Join-Path $root 'Work/DesertEagleFerro_20261227/Game_R6'
    [void][IO.Directory]::CreateDirectory($dir)
    $prefix=Join-Path $dir ("$Step-"+[guid]::NewGuid().ToString('N'))
    & "$root/Tools/Build/Invoke-UEPython.ps1" -ScriptPath "$PSScriptRoot/$file" -Options @('-stdout','-FullStdOutLogOutput',"-abslog=$prefix.log") -OutputPath "$prefix.console"
    $rc=$LASTEXITCODE
} finally { $env:FERRO_LOG=$prior }
exit $rc
