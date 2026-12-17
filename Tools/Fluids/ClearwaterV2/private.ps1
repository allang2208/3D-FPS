# Private editor DLL for the standalone sample. Never replaces a loaded production DLL.
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..')).Replace('\','/')
$bin="$root/Work/WaterV2/Stage/Linked"
$obj="$root/Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME"
$compiler='C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64'
$original="$obj/UnrealEditor-FPSGAME.dll.rsp"
$ld=[IO.File]::ReadAllText($original)
$ld=$ld.Replace("$root/Binaries/Win64/UnrealEditor-FPSGAME.","$bin/UnrealEditor-FPSGAME.").Replace("$obj/UnrealEditor-FPSGAME.", "$bin/UnrealEditor-FPSGAME.")
if(!$ld.Contains('/OUT:"'+$bin+'/UnrealEditor-FPSGAME.dll"') -or !$ld.Contains('/PDB:"'+$bin+'/UnrealEditor-FPSGAME.pdb"')){throw 'Unexpected UBT outputs'}
$uht=Get-ChildItem $obj -Filter 'Module.FPSGAME.*.cpp' |Select-String -Pattern 'RiverPilotFXSubsystem.gen.cpp'|Select-Object -ExpandProperty Filename -First 1
if (!$uht){throw "Missing generated subsystem registration"}
New-Item -ItemType Directory -Force -Path $bin|Out-Null
Set-Location 'E:/Program Files (x86)/UE_5.8/Engine/Source'
$bad=0
foreach($src in @('HedgeMazeDungeonGenerator.cpp','RiverPilotFXSubsystem.cpp','RiverNativeOptics.cpp',$uht,'ClearwaterContactPatch.cpp','ClearwaterReview.cpp')){
    if ($src -like 'Clearwater*' -and !$ld.Contains("$obj/$src.obj")){
        $c=[IO.File]::ReadAllText("$obj/HedgeMazeDungeonGenerator.cpp.obj.rsp").Replace('Dungeons/HedgeMazeDungeonGenerator.cpp',"Water/$src").Replace("$obj/HedgeMazeDungeonGenerator.cpp.","$obj/$src.")
        $ld+=[Environment]::NewLine+'"'+$bin+'/'+$src+'.obj"'+[Environment]::NewLine
    }else{
        $c=[IO.File]::ReadAllText("$obj/$src.obj.rsp")
        if(!$ld.Contains("$obj/$src.obj")){throw "Unexpected linker inputs $src"}
        $ld=$ld.Replace("$obj/$src.obj","$bin/$src.obj")
    }
    $c=$c.Replace("$obj/$src.obj","$bin/$src.obj").Replace("$obj/$src.sarif","$bin/$src.sarif").Replace("$obj/$src.dep.json","$bin/$src.dep.json")
    if(!$c.Contains('/Fo"'+$bin+'/'+$src+'.obj"')){throw "Unexpected output $src"}
    [IO.File]::WriteAllText("$bin/$src.rsp",$c,[Text.Encoding]::Unicode)
    & "$compiler/cl.exe" "@$bin/$src.rsp" 2>&1 | Tee-Object -FilePath "$bin/$src.log"
    if($LASTEXITCODE -ne 0){$bad+=1}
}
if($bad -gt 0){throw "Compile failures $bad"}
[IO.File]::WriteAllText("$bin/link.rsp",$ld,[Text.Encoding]::Unicode)
& "$compiler/link.exe" "@$bin/link.rsp" 2>&1|Tee-Object -FilePath "$bin/link.log"
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
Write-Output 'CW2 linked'
