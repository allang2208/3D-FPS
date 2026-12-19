# One bounded wait for the active project to become available. No editor operations.
param([int]$Minutes=120)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $root 'Work/DE50X_Melee_20261218'
$state=Join-Path $work 'build_state.txt'
$receipt=Join-Path $work 'build_receipt.json'
$deadline=(Get-Date).AddMinutes($Minutes)
$guard=[Threading.Mutex]::new($false,'Local\FPSGAME-DesertMelee-Queue')
if(!$guard.WaitOne(0)){exit 9}
try {
    & "$PSScriptRoot/when_free.ps1" -Minutes $Minutes
    $code=$LASTEXITCODE
    if($code -eq 8 -and (Get-Date) -ge $deadline){
        Add-Content -LiteralPath $state -Value "Wait expired at $(Get-Date -Format o)"
        exit $code
    }
    if(!(Test-Path -LiteralPath $receipt)){throw "No FPSGAMEEditor receipt (exit $code)"}
    $result=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
    "FPSGAMEEditor exit $($result.exit) at $(Get-Date -Format o) | $($result.log)" | Set-Content -LiteralPath $state
    if($code -eq 0 -and $result.exit -eq 0){
        $archive='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DE50X_Melee_20261218'
        if(Test-Path -LiteralPath $archive){
            $dst=Join-Path $archive "build_receipt_$($result.stamp).json"
            if(!(Test-Path -LiteralPath $dst)){[IO.File]::Copy($receipt,$dst,$false)}
        }
    }
    exit $code
} catch {
    Add-Content -LiteralPath $state -Value $_.Exception.Message
    throw
} finally {
    $guard.ReleaseMutex()
    $guard.Dispose()
}
