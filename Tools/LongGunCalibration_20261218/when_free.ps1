param([int]$Minutes=15)
$ErrorActionPreference='Stop'
$project=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $project 'Work/LongGunCalibration_20261218'
[void](New-Item -ItemType Directory -Path $work -Force)
$until=(Get-Date).AddMinutes($Minutes)
$dll=Join-Path $project 'Binaries/Win64/UnrealEditor-FPSGAME.dll'
$previous=''
do{
    $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='UnrealBuildTool.exe' OR Name='dotnet.exe' OR Name='link.exe'" | Where-Object {
        ($_.CommandLine -match 'D:[\\/]FPS3D[\\/]FPSGAME[\\/]' -and $_.CommandLine -match 'FPSGAME\.uproject|FPSGAMEEditor') -or ($_.Name -like 'UnrealEditor*' -and [string]::IsNullOrEmpty($_.CommandLine))
    }
    $reason=''
    if($busy){$reason="Project in use: $($busy.ProcessId -join ',')"}
    elseif(Test-Path -LiteralPath $dll){
        try{$h=[IO.File]::Open($dll,'Open','ReadWrite','None');$h.Dispose()}
        catch{$reason='DLL in use'}
    }
    $plugin=Join-Path $project 'Plugins/ColdSteelNet/Binaries/Win64/UnrealEditor-ColdSteelNet.dll'
    if(!$reason -and (Test-Path -LiteralPath $plugin)){
        try{$h=[IO.File]::Open($plugin,'Open','ReadWrite','None');$h.Dispose()}
        catch{$reason='ColdSteelNet DLL in use'}
    }
    if(!$reason){
        'Starting FPSGAMEEditor'|Set-Content -LiteralPath "$work/build_state.txt"
        & "$PSScriptRoot/build.ps1"
        exit $LASTEXITCODE
    }
    if($reason -ne $previous){$reason|Set-Content -LiteralPath "$work/build_state.txt";$previous=$reason}
    if((Get-Date) -ge $until){break}
    Start-Sleep -Seconds 12
}while((Get-Date) -le $until)
Write-Output $previous
exit 8
