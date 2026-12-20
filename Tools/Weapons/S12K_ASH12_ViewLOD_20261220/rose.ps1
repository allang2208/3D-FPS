$ErrorActionPreference='Stop'
# Do not run both large skinned meshes through the reducer concurrently.
$running=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'"|Where-Object {$_.CommandLine -match 'SightLegendLOD.uproject'}
foreach($proc in $running){
    Wait-Process -Id $proc.ProcessId -ErrorAction SilentlyContinue
}
if(Test-Path -LiteralPath 'F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/Release/RL.json'){return}
& "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" -B "$PSScriptRoot/seed_rose.py"
if($LASTEXITCODE){throw 'Source assembly incomplete'}
& "$PSScriptRoot/rose_stage.ps1" -Task rose
exit $LASTEXITCODE
