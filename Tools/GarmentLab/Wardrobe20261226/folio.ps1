$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:NODE_PATH="$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
$python="$env:LOCALAPPDATA/Programs/Python/Python311/python.exe"
$batch="$env:FPS_ART_PRODUCTION/Wardrobe20261226"
$root="$batch/FolioHost"
$art="$env:FPS_ART_PRODUCTION/SourceAssets/Items/EquipmentBlueprint/20261226-Complete"
$review="F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Folio"
$cache=Join-Path (Split-Path $env:FPS_ART_PRODUCTION) 'Caches/DerivedDataCache'
$cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
& $python "$PSScriptRoot/folio.py"
if($LASTEXITCODE){throw 'Prepare failed'}
& node "$p/Tools/Items/EquipmentBlueprint/Pages/Rifles/print.cjs" $art $review 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' --pistols --product=ue_desert_eagle
if($LASTEXITCODE){throw 'Printing failed'}
New-Item -ItemType Directory -Path "$root/Content","$root/Config" -Force | Out-Null
@{'FileVersion'=3;EngineAssociation='5.8';Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true})} | ConvertTo-Json -Depth 4 | Set-Content "$root/FolioHost.uproject" -Encoding utf8
$log="$batch/folio_$(Get-Date -Format yyyyMMdd_HHmmss).log"
& $cmd "$root/FolioHost.uproject" -run=pythonscript "-script=$PSScriptRoot/import_folio.py" -nullrhi -unattended -nosplash -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoShaderCompile -NoPythonPipInstall "-abslog=$log" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'WARDROBE|Traceback|Python: Error|Fatal error'){Write-Output $_}}
if($LASTEXITCODE){throw "Folio stopped $log"}
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne()} catch [System.Threading.AbandonedMutexException]{$held=$true}
    & $python "$PSScriptRoot/folio.py" --publish
    if($LASTEXITCODE){throw 'Publication failed'}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
