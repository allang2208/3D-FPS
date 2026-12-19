$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work = Join-Path $projectRoot 'Work/DesertEagle_Game_20261217'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$log = Join-Path $work "editor-build-$stamp.log"
$target = 'FPSGAMEEditor'
$engine = 'E:/Program Files (x86)/UE_5.8/Engine'
& "$engine/Build/BatchFiles/Build.bat" $target Win64 Development "-Project=$projectRoot/FPSGAME.uproject" -WaitMutex -NoHotReloadFromIDE -MaxParallelActions=8 *> $log
$code = $LASTEXITCODE
@{target=$target; stamp=$stamp; log=$log; exit=$code; engine=$engine} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'build_receipt.json') -Encoding utf8
Get-Content -LiteralPath $log -Tail 12
exit $code
