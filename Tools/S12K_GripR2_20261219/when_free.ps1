param([int]$Minutes=15)
$ErrorActionPreference='Stop'
$project=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $project 'Work/S12K_GripR2_20261219'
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
        $gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
        $held=$false
        try {
            try{$held=$gate.WaitOne(0)}catch [Threading.AbandonedMutexException]{$held=$true}
            if($held){
                'Starting FPSGAMEEditor'|Set-Content -LiteralPath "$work/build_state.txt"
                & "$PSScriptRoot/build.ps1"
                $code=$LASTEXITCODE
                if(!$code){exit 0}
                $record=Get-Content -LiteralPath "$work/build_receipt.json" -Raw|ConvertFrom-Json
                if(!(Select-String -LiteralPath $record.log -Pattern 'LNK1104.*UnrealEditor-(FPSGAME|ColdSteelNet).dll' -Quiet)){exit $code}
                $reason='DLL in use during link'
            }else{$reason='UE batch busy'}
        }finally{
            if($held){$gate.ReleaseMutex()}
            $gate.Dispose()
        }
    }
    if($reason -ne $previous){$reason|Set-Content -LiteralPath "$work/build_state.txt";$previous=$reason}
    if((Get-Date) -ge $until){break}
    Start-Sleep -Seconds 5
}while((Get-Date) -le $until)
Write-Output $previous
exit 8
