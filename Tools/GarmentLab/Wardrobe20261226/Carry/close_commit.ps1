# Serialize only the guarded asset exchange and commandlets. Work files use the private audit folder.
param([switch]$Rescan)
$ErrorActionPreference='Stop'
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$py="$env:LOCALAPPDATA/Programs/Python/Python311/python.exe"
$dir="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry/Close27"
$workRoot="$PSScriptRoot/../../../../Work/GarmentLab/Wardrobe20261226/Close27"
if(!$Rescan){
    $gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
    $held=$false
    try {
        try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
        if(Get-Process UnrealEditor -ErrorAction SilentlyContinue){throw 'Interactive editor is busy'}
        & $py "$PSScriptRoot/close_publish.py" publish
        if($LASTEXITCODE){throw 'No overwrite on source conflict'}
        foreach($report in 'geometry','decision','contact','manifest'){
            Copy-Item -LiteralPath "$workRoot/$report.json" -Destination "$dir/$report.json"
        }
    } finally {if($held){$gate.ReleaseMutex()};$gate.Dispose()}
}
foreach($name in 'close_cold','contact','lifecycle'){
    & "$PSScriptRoot/batch.ps1" $name Close27
    if($LASTEXITCODE){throw $name}
}
& $py "$PSScriptRoot/close_publish.py" register
if($LASTEXITCODE){throw 'Registration failed'}
& $py "$PSScriptRoot/close_report.py"
if($LASTEXITCODE){throw 'Report failed'}
