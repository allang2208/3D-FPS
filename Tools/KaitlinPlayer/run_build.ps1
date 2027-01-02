param([ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$ReceiptName=('build-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')))
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
$work=Join-Path $project 'Work/PLR-KAIT-R01'
New-Item -ItemType Directory -Path $work -Force | Out-Null
$receipt=Join-Path $work ($ReceiptName+'.json')
if(Test-Path -LiteralPath $receipt) {throw 'Choose an unused receipt name.'}
& (Join-Path $queue 'Build-Editor.ps1') -WaitForEditor -ReceiptPath $receipt
