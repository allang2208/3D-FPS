param([ValidateSet('editor','balance_r2')][string]$LogPrefix='editor')
$ErrorActionPreference='Stop'
$projectRoot=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$workRoot=Join-Path $projectRoot 'Work/AutumnPheasant_20261227/Game_R1'
[void][IO.Directory]::CreateDirectory($workRoot)
$receipt=Join-Path $workRoot "$LogPrefix-$PID.json"
try {
    & "$projectRoot/Tools/Build/Build-Editor.ps1" -AssetMutex -WaitForEditor -ReceiptPath $receipt *> "$workRoot/$LogPrefix.out"
} finally {
    if (Test-Path -LiteralPath $receipt) {
        $r=[IO.File]::ReadAllText($receipt)|ConvertFrom-Json
        if ($r.Log -and (Test-Path -LiteralPath $r.Log)) {Copy-Item -LiteralPath $r.Log -Destination "$workRoot/$LogPrefix.log"}
    }
    Get-Content -LiteralPath "$workRoot/$LogPrefix.out" -Tail 12
}
