param([Parameter(Mandatory)][string]$Stage,[string]$Engine='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work=(Resolve-Path "$root/Work/S12KTacticalReview_20261220").Path
$env:S12KReview_REVIEW_DIR=$work
py -3.11 -B "$PSScriptRoot/read_meshes.py" --stage "$Stage" "$work"
if ($LASTEXITCODE){throw 'Stage failed'}
& "$Engine/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$Stage/ReadS12KReview.uproject" '-run=pythonscript' "-script=$PSScriptRoot/read_meshes.py" '-nullrhi' '-nosound' '-nosplash' '-nop4' '-NoLiveCoding' '-NoTurnkey' '-NoAutoSDK' '-NoAssetRegistryCacheWrite' '-Multiprocess' '-NoCrashDialog' '-unattended' '-NoAutoSave' '-NoShaderCompile' '-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache' '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen' '-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT' "-abslog=$work/read.log" '-stdout' *> "$work/read-console.log"
$code=$LASTEXITCODE
Get-Content "$work/read.log" -Tail 6
if($code){throw "Read returned $code"}
py -3.11 -B "$PSScriptRoot/read_meshes.py" --pack "$work"
