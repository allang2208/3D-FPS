# The dedicated notebook publisher never invokes the old shared folio launcher.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$queue = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../Build/Invoke-UEPython.ps1')).Path
$scriptPath = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'import_ue.py')).Path
& $queue -ScriptPath $scriptPath
if ($LASTEXITCODE) { throw "AfternoonNotebook admission/import failed ($LASTEXITCODE). Inspect the ticket." }
