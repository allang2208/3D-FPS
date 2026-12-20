# One normal build after the user's editor session ends. No editor control.
param([int]$Minutes=90)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$work=Join-Path $root 'Work/M16A2_MW19_20261218/MagazineR2'
$status=Join-Path $work 'build_status.txt'
$log=Join-Path $work 'build_output.txt'
$gate=[Threading.Mutex]::new($false,'Local\FPSGAME-M16A2-MagazineR2')
$own=$false
function Set-MagazineBuildStatus([string]$message) {
    Add-Content -LiteralPath $status -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $message"
}
try {
    try { $own=$gate.WaitOne(0) } catch [Threading.AbandonedMutexException] { $own=$true }
    if(!$own){return}
    $end=(Get-Date).AddMinutes($Minutes)
    Set-MagazineBuildStatus "Waiting for FPSGAMEEditor release until $($end.ToString('s'))"
    while((Get-Date) -lt $end){
        $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='UnrealBuildTool.exe' OR Name='dotnet.exe'"|Where-Object {
            ($_.Name -like 'UnrealEditor*' -and ([string]::IsNullOrWhiteSpace($_.CommandLine) -or $_.CommandLine -match 'FPSGAME\.uproject')) -or $_.CommandLine -match 'UnrealBuildTool.+FPSGAMEEditor'
        }
        if($busy){Start-Sleep -Seconds 12;continue}
        Set-MagazineBuildStatus 'Starting FPSGAMEEditor Win64 Development'
        try{
            & "$root/Tools/Build/Build-Editor.ps1" *> $log
        }catch{
            if($_.Exception.Message -like '*close the FPSGAME editor*'){Start-Sleep -Seconds 12;continue}
            throw
        }
        $last=Select-String -LiteralPath $log -Pattern 'Editor modules built.+(build-\d{8}-\d{6}\.log)'|Select-Object -Last 1
        if(!$last){throw 'Build receipt not found'}
        $name=$last.Matches[0].Groups[1].Value
        Set-MagazineBuildStatus "Built $name"
        & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" -B "$PSScriptRoot/receipt.py" $name
        if($LASTEXITCODE){throw 'Unable to archive build receipt'}
        return
    }
    Set-MagazineBuildStatus 'Timed out. No process was stopped.'
}catch{
    Set-MagazineBuildStatus $_.Exception.Message
    throw
}finally{
    if($own){$gate.ReleaseMutex()}
    $gate.Dispose()
}
