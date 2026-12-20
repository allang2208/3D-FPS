$ErrorActionPreference='Stop'
$path='F:/FPSGAMEData/ArtProduction/WeaponSessionCloseout_20261220/Net/FPSGAME'
$deadline=(Get-Date).AddMinutes(40)
do{
    $busy=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe' OR Name='dotnet.exe' OR Name='cl.exe' OR Name='link.exe' OR Name='UnrealBuildTool.exe'"|Where-Object{
       $_.Name -in @('cl.exe','link.exe','UnrealBuildTool.exe') -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or ($_.Name -eq 'UnrealEditor-Cmd.exe' -and ([string]$_.CommandLine).Replace('\','/').Contains($path))
    })
    if($busy.Count){Start-Sleep -Seconds 12}
    if((Get-Date) -ge $deadline){throw 'Build still running'}
}while($busy.Count)
& py -3.11 -B -u "$PSScriptRoot/isolated_link.py"
if($LASTEXITCODE){throw 'No private module to run'}
& py -3.11 -B -u "$PSScriptRoot/loopback.py"
if($LASTEXITCODE){throw 'See UDP session logs'}
