# Builds the offline texture baker in the disposable task workspace.
[CmdletBinding()]
param(
    [string]$EngineRoot = 'E:/Program Files (x86)/UE_5.8/Engine',
    [string]$Msvc = 'C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207',
    [string]$Sdk = 'C:/Program Files (x86)/Windows Kits/10',
    [string]$Version = '10.0.26100.0'
)
$ErrorActionPreference = 'Stop'
$toolName = Split-Path -Leaf $PSScriptRoot
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$wk = Join-Path $root "Work/$toolName"
$em = Join-Path $EngineRoot 'Source/ThirdParty/Intel/Embree/Deploy/embree-4.3.3'
$src = Join-Path $PSScriptRoot 'occlusion.cpp'
New-Item -ItemType Directory -Force -Path $wk | Out-Null
Push-Location -LiteralPath $wk
try {
    & "$Msvc/bin/Hostx64/x64/cl.exe" /nologo /O2 /openmp /arch:AVX2 /fp:fast /MD /std:c++17 /LD /EHsc `
        "/I$Msvc/include" "/I$Sdk/Include/$Version/ucrt" "/I$Sdk/Include/$Version/um" "/I$Sdk/Include/$Version/shared" `
        "/I$em/include" $src /link "/LIBPATH:$Msvc/lib/x64" "/LIBPATH:$Sdk/Lib/$Version/um/x64" `
        "/LIBPATH:$Sdk/Lib/$Version/ucrt/x64" "$em/VS2015/x64/lib/embree4.lib" /OUT:occlusion.dll
    if ($LASTEXITCODE -ne 0) { throw "Occlusion build failed with exit code $LASTEXITCODE" }
}
finally {
    Pop-Location
}
