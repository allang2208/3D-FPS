param([int]$Minutes=10)
$ErrorActionPreference='Stop'
$endTime=(Get-Date).AddMinutes($Minutes)
do {
    $busy=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object { !$_.CommandLine -or $_.CommandLine -match 'FPSGAME\.uproject|\sFPSGAME(\s|$)' }
    if(!$busy){
        try {
            & "$PSScriptRoot/publish.ps1"
            exit $LASTEXITCODE
        } catch {
            if($_.Exception.Message -notlike '*Mesh publication deferred*'){throw}
        }
    }
    Start-Sleep -Seconds 7
} while((Get-Date) -lt $endTime)
throw 'FPSGAME in use; publication deferred'
