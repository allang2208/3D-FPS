$ErrorActionPreference='Stop'
$project=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$w=Join-Path $project 'Work/PistolCloseout_20261218'
$deadline=(Get-Date).AddMinutes(15)
while($true) {
    $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" |
      Where-Object {!$_.CommandLine -or $_.CommandLine -match 'FPSGAME\.uproject|D:[\\/]FPS3D[\\/]FPSGAME[\\/]'}
    if(!$busy){break}
    "Waiting until project idle: $($busy.ProcessId -join ',')" |Set-Content "$w/finalize.txt"
    if((Get-Date) -ge $deadline){exit 8}
    Start-Sleep -Seconds 6
}
'Publishing'|Set-Content "$w/finalize.txt"
& "$PSScriptRoot/publish.ps1"
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
'Building'|Set-Content "$w/finalize.txt"
& "$PSScriptRoot/when_free.ps1"
$code=$LASTEXITCODE
"Final build exit $code"|Set-Content "$w/finalize.txt"
exit $code
