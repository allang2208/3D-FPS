# Rebuild a garment in an isolated authoring batch. Existing public assets stay untouched.
param(
    [string]$Run=('Habit-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')),
    [string]$Root='D:/FPS3D/_tools/GarmentLab',
    [string]$Source='F:/FPSGAMEData/ArtProduction/SourceAssets',
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
    [ValidateSet('Sewn','Retopo','Bound')][string]$Through='Bound'
)
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a new batch name'}
$project=(Resolve-Path "$PSScriptRoot/../..").Path
$work=Join-Path $project 'Work/GarmentLab/DrownedNun'
$stages=@('Sewn','Retopo','Bound')
$last=[Array]::IndexOf($stages,$Through)
for($i=0;$i -le $last;$i++){
    if(Test-Path -LiteralPath "$work/$Run-$($stages[$i])"){throw 'Choose an unused batch name'}
}
# Each script configures its own Python, process count, caches and working directory.
# Use child PowerShell processes so none of those values leak into the caller.
$pwsh=(Get-Process -Id $PID).Path
foreach($i in 0..$last){
    $version=$i+3
    $batch="$Run-$($stages[$i])"
    $params=@('-NoProfile','-File',"$PSScriptRoot/DrownedNunR$version/make.ps1",'-Run',$batch,'-Root',$Root,'-Source',$Source,'-Blender',$Blender)
    if($i -eq 1){$params+=@('-HighSource',"$work/$Run-Sewn")}
    if($i -eq 2){$params+=@('-LowSource',"$work/$Run-Retopo")}
    & $pwsh @params
    if($LASTEXITCODE){throw "Stopped during $batch. Retain its production logs."}
}
Write-Output "$work/$Run-$Through"
