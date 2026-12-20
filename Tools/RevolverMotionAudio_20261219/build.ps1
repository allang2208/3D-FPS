$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work = Join-Path $projectRoot 'Work/RevolverMotionAudio_20261219'
$guard=[Threading.Mutex]::new($false,'Local\FPSGAME-RevolverMotionAudio-Build')
if(!$guard.WaitOne(0)){Write-Output 'This build is already active';return}
try{
$receipt=Join-Path $work 'build_receipt.json'
if(Test-Path -LiteralPath $receipt){
    $previous=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
    $old=Join-Path $work "build_receipt_$($previous.stamp).json"
    if(!(Test-Path $old)){Copy-Item -LiteralPath $receipt -Destination $old}
}
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$log = Join-Path $work "editor-build-$stamp.log"
$target = 'FPSGAMEEditor'
$engine = 'E:/Program Files (x86)/UE_5.8/Engine'
& "$engine/Build/BatchFiles/Build.bat" $target Win64 Development "-Project=$projectRoot/FPSGAME.uproject" -WaitMutex -NoHotReloadFromIDE -MaxParallelActions=8 *> $log
$code = $LASTEXITCODE
@{target=$target; stamp=$stamp; log=$log; exit=$code; engine=$engine} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $work 'build_receipt.json') -Encoding utf8
Get-Content -LiteralPath $log -Tail 12
}finally{$guard.ReleaseMutex();$guard.Dispose()}
exit $code
