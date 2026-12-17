# One editor build, with the same guard as the official launcher. No live reload or automatic restart.
$ErrorActionPreference='Stop'
$project=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../..'))
Set-Location -LiteralPath $project
$out=Join-Path $project 'Saved/BuildEditor'
New-Item -ItemType Directory -Path $out -Force | Out-Null
$log=Join-Path $out 'HedgeMaze-V50-build.txt'
function Write-HedgeBuildState([string]$message){
    Add-Content -LiteralPath $log -Value ("{0:s}  {1}" -f (Get-Date),$message) -Encoding utf8
}
function Get-HedgeEditorBusy {
    $busy=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {
        [string]::IsNullOrWhiteSpace($_.CommandLine) -or $_.CommandLine -match 'FPSGAME\.uproject'
    })
    return $busy.Count -gt 0
}
$limit=(Get-Date).AddHours(3)
Write-HedgeBuildState "V50 queued for FPSGAMEEditor, process $PID"
try{
    while((Get-Date) -lt $limit){
        if(Get-HedgeEditorBusy){Start-Sleep -Seconds 12;continue}
        Start-Sleep -Seconds 3
        if(Get-HedgeEditorBusy){continue}
        Write-HedgeBuildState 'Starting Tools/Build/Build-Editor.ps1'
        & (Join-Path $project 'Tools/Build/Build-Editor.ps1') *>&1 | Out-File -FilePath $log -Encoding utf8 -Append
        Write-HedgeBuildState 'SUCCESS'
        exit 0
    }
    Write-HedgeBuildState 'Window expired while the editor was in use. No editor process stopped.'
    exit 2
}catch{
    Write-HedgeBuildState ("FAILED " + $_.Exception.Message)
    exit 1
}
