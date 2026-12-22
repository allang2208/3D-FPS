param([string]$Data='F:/FPSGAMEData',[string]$Engine='E:/Program Files (x86)/UE_5.8/Engine')
$ErrorActionPreference='Stop'
$env:DN_SRC="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun/Game_R11"
$env:DN_BATCH="$Data/ArtProduction/DrownedNun/20261222-Integration"
$env:DN_PHYSICS='0'
$stage="$env:DN_BATCH/Author"
New-Item -Type Directory -Path "$stage/Content","$stage/Config" -Force |Out-Null
'{"FileVersion":3,"EngineAssociation":"5.8","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}'|Set-Content -LiteralPath "$stage/DNAuthor.uproject" -Encoding utf8
$log="$env:DN_BATCH/Author-$(Get-Date -Format HHmmss).log"
& "$Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$stage/DNAuthor.uproject" -NullRHI -unattended -nop4 -nosplash -nosound -NoAutoSDK -NoLiveCoding -NoTurnkey -Multiprocess -NoShaderCompile -run=pythonscript "-script=$PSScriptRoot/import_game.py" "-abslog=$log" "-LocalDataCachePath=$Data/Caches/DerivedDataCache" "-ZenDataPath=$Data/Caches/DerivedDataCache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Data/Caches/DerivedDataCache/VT" *> "$log.stdout.txt"
if($LASTEXITCODE -ne 0 -or !(Select-String -LiteralPath $log -SimpleMatch 'DN FINISHED' -Quiet)){
    Select-String -LiteralPath $log -Pattern 'LogPython:|Error:|Fatal' | Select-Object -Last 14
    throw "Import failed $log"
}
Write-Output "Staged $log"
