# Link the real editor objects to a private directory while the production DLL
# is pinned by PIE. No replacement of running executables or shared objects.
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../..')).Replace('\','/')
$bin="$root/Work/HedgeMazeCamp/A50Stage/Linked"
$obj="$root/Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME"
$name='HedgeMazeDungeonGenerator.cpp'
$compiler='C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64'
$c=[IO.File]::ReadAllText("$obj/$name.obj.rsp")
$ld=[IO.File]::ReadAllText("$obj/UnrealEditor-FPSGAME.dll.rsp")
if(!$c.Contains("$obj/$name.obj") -or !$ld.Contains("$obj/$name.obj")){throw "No UBT compile action"}
New-Item -ItemType Directory -Force -Path $bin | Out-Null
$c=$c.Replace("$obj/$name.","$bin/$name.")
$ld=$ld.Replace("$obj/$name.obj","$bin/$name.obj").Replace("$root/Binaries/Win64/UnrealEditor-FPSGAME.","$bin/UnrealEditor-FPSGAME.")
if(!$c.Contains('/Fo"'+$bin+'/'+$name+'.obj"') -or !$ld.Contains('/OUT:"'+$bin+'/UnrealEditor-FPSGAME.dll"') -or !$ld.Contains('/PDB:"'+$bin+'/UnrealEditor-FPSGAME.pdb"')){throw 'Unexpected UBT output paths'}
[IO.File]::WriteAllText("$bin/compile.rsp",$c,[Text.Encoding]::Unicode)
[IO.File]::WriteAllText("$bin/link.rsp",$ld,[Text.Encoding]::Unicode)
Set-Location 'E:/Program Files (x86)/UE_5.8/Engine/Source'
& "$compiler/cl.exe" "@$bin/compile.rsp" 2>&1|Tee-Object -FilePath "$bin/compile.log"
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
& "$compiler/link.exe" "@$bin/link.rsp" 2>&1|Tee-Object -FilePath "$bin/link.log"
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
Get-Item "$bin/UnrealEditor-FPSGAME.dll" | Select-Object Name,Length,LastWriteTime
