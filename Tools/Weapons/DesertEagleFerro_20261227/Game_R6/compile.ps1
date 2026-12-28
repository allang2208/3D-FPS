$ErrorActionPreference='Stop'
. "$PSScriptRoot/../../../../Tools/Build/BuildWindow.ps1"
if (!(Get-FpsV3Parent)) {
    & "$PSScriptRoot/../../../../Tools/Build/Invoke-QueuedTask.ps1" -Kind Native -ScriptPath $PSCommandPath -RequiredMB 5120 -MaxActions 1
    exit $LASTEXITCODE
}
$root=if($env:FPS_ART_DATA){$env:FPS_ART_DATA}else{'F:/FPSGAMEData'}
$weapon=Split-Path (Split-Path $PSScriptRoot -Parent) -Leaf
$batch=Split-Path $PSScriptRoot -Leaf
$work=Join-Path $root "ArtProduction/SourceAssets/Weapons/$weapon/$batch"
$source=Join-Path $PSScriptRoot 'reduce.cpp'
$envFile="${env:ProgramFiles}\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
New-Item -ItemType Directory -Force $work,(Join-Path $root "ArtReviews/Weapons/$weapon/$batch")|Out-Null
Push-Location $work
try {
    & cmd.exe /d /c ('call "'+$envFile+'" >nul && cl.exe /nologo /std:c++17 /O2 /EHsc /LD /MD "'+$source+'" /Fe:ferro_reduce.dll')
    if($LASTEXITCODE -ne 0){throw 'Compilation failed'}
} finally { Pop-Location }
