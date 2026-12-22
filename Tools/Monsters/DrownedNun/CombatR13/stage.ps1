param([string]$Data='F:/FPSGAMEData',[string]$Engine='E:/Program Files (x86)/UE_5.8/Engine')
$ErrorActionPreference='Stop'

$env:DN_BATCH="$Data/ArtProduction/DrownedNun/20261222-CombatR13"
$env:DN_SCRIPT=$PSScriptRoot
$stage="$env:DN_BATCH/Author"
New-Item -Type Directory -Path "$stage/Content","$stage/Config" -Force |Out-Null
'{"FileVersion":3,"EngineAssociation":"5.8","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}'|Set-Content -LiteralPath "$stage/DNAuthor.uproject" -Encoding utf8
$log="$env:DN_BATCH/Author-$(Get-Date -Format HHmmss).log"
& "$Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$stage/DNAuthor.uproject" -NullRHI -unattended -nop4 -nosplash -nosound -NoAutoSDK -NoLiveCoding -NoTurnkey -Multiprocess -NoShaderCompile -run=pythonscript "-script=$PSScriptRoot/ward.py" "-abslog=$log" "-LocalDataCachePath=$Data/Caches/DerivedDataCache" "-ZenDataPath=$Data/Caches/DerivedDataCache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Data/Caches/DerivedDataCache/VT" *> "$log.stdout.txt"
if($LASTEXITCODE -ne 0 -or !(Select-String -LiteralPath $log -SimpleMatch 'DNR13_COMPLETE Ward' -Quiet)){
    Select-String -LiteralPath $log -Pattern 'LogPython:|Error:|Fatal' | Select-Object -Last 14
    throw "Import failed $log"
}
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$relative='Content/Monsters/DrownedNun/Materials/M_DN_Ward.uasset'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
    # The one new, previously nonexistent package can be installed without touching loaded assets.
    [IO.File]::Copy("$stage/$relative","$project/$relative",$false)
    [ordered]@{package='/Game/Monsters/DrownedNun/Materials/M_DN_Ward';source="$stage/$relative";sha256=(Get-FileHash -LiteralPath "$stage/$relative").Hash} | ConvertTo-Json| Set-Content -LiteralPath "$env:DN_BATCH/installed.json" -Encoding utf8
    Write-Output "Added $relative"
} finally {
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
