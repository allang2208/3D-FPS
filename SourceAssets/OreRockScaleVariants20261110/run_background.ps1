param([string]$OutputDirectory)
$ErrorActionPreference='Stop'
$python=Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
$entry=Join-Path $PSScriptRoot 'install_assets.py'
if ($OutputDirectory) {
    & $python -B -X utf8 $entry --output $OutputDirectory
} else {
    & $python -B -X utf8 $entry
}
if ($LASTEXITCODE -ne 0) {throw 'Offline ore reconstruction failed.'}
