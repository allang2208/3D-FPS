# Publish the four lettering-related masks/textures only, preserving previous packages.
param([Parameter(Mandatory)][string]$Batch,[Parameter(Mandatory)][string]$Source)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path
$target=(Get-Item -LiteralPath (Join-Path $root 'Content')).Target
if($target -ne 'F:\FPSGAMEData\Content'){throw 'Unexpected production Content target'}
if(Get-CimInstance Win32_Process | Where-Object {($_.Name -like 'UnrealEditor*exe' -and $_.CommandLine -match 'FPSGAME.uproject') -or $_.Name -eq 'FPSGAME.exe'}){throw 'Live FPSGAME packages in use'}
$rel='Weapons/TacticalDevices20260913/RL01_R4/Textures'
$dir=Join-Path $target $rel
$prior=Join-Path (Split-Path $Batch) "Game_R4/Stage/Content/$rel"
$stage=Join-Path $Batch "Stage/Content/$rel"
$backup=Join-Path $Batch 'Before'
$incoming=Join-Path $Batch 'Incoming'
$report=Join-Path $Batch 'lettering.json'
if((Test-Path -LiteralPath $report) -or (Test-Path -LiteralPath $backup)){throw 'Existing receipt or recovery state preserved'}
$assets=Get-Content (Join-Path $Batch 'surface.json') -Raw -Encoding utf8 |ConvertFrom-Json
$items=@()
foreach($k in 'BaseColor','ORM','NormalDX','ShellMask'){
    $name="T_RL01_"+$k+"_4K"
    if($assets -notcontains "/Game/$rel/$name"){throw "Unstaged $name"}
    $file=$name+'.uasset'
    $live=Join-Path $dir $file
    $next=Join-Path $stage $file
    $h=(Get-FileHash -LiteralPath $live).Hash
    if($h -ne (Get-FileHash -LiteralPath (Join-Path $prior $file)).Hash){throw "Current package differs from R4: $live"}
    $items+=[ordered]@{file=$file;live=$live;input=$next;backup=(Join-Path $backup $file);original=$h;new=(Get-FileHash -LiteralPath $next).Hash}
}
New-Item -ItemType Directory -Path $backup,$incoming -Force|Out-Null
foreach($row in $items){Copy-Item -LiteralPath $row.input -Destination (Join-Path $incoming $row.file)}
$done=@()
try{
    foreach($row in $items){
        if((Get-FileHash -LiteralPath $row.live).Hash -ne $row.original){throw "Concurrent edit: $($row.file)"}
        [IO.File]::Replace((Join-Path $incoming $row.file),$row.live,$row.backup)
        $done+=$row
    }
} catch {
    foreach($row in $done){
        if((Get-FileHash -LiteralPath $row.live).Hash -eq $row.new){Copy-Item -LiteralPath $row.backup -Destination $row.live -Force}
    }
    throw
}
[ordered]@{published=(Get-Date -Format 'yyyyMMdd-HHmmss');font='BL-01 B';source=$Source;original='Game_R4';textures=$done;runtime_tested=$false}|ConvertTo-Json -Depth 5|Set-Content $report -Encoding utf8
Write-Output "Lettering packages published: $($done.Count)"
