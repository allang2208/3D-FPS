param([switch]$CompileOnly,[switch]$LinkOnly)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
if(!(Test-Path -LiteralPath "$root\FPSGAME.uproject")){throw 'Project'}
$dst="F:\FPSGAMEData\ArtProduction\OutpostWorkers\StaffCloseout_20261220\Audit"
if(!(Test-Path -LiteralPath "$dst\FPSGAME.uproject")){
 New-Item -ItemType Directory -Path "$dst\Binaries\Win64","$dst\Intermediate\CachedAssetRegistry" -Force |Out-Null
 foreach($n in 'FPSGAME.uproject','Shaders','Config'){Copy-Item -LiteralPath "$root\$n" -Destination $dst -Recurse}
 foreach($n in 'Content','Plugins'){New-Item -ItemType Junction -Path "$dst\$n" -Target "$root\$n"|Out-Null}
 foreach($f in Get-ChildItem "$root\Binaries\Win64" -File|Where-Object {($_.Extension -eq '.dll' -or $_.Name -eq 'UnrealEditor.modules') -and $_.Name -ne 'UnrealEditor-FPSGAME.dll'}){Copy-Item -LiteralPath $f.FullName -Destination "$dst\Binaries\Win64"}
 $cache="$root\Intermediate\CachedAssetRegistry"
 $n=(Get-Content -LiteralPath "$cache\CachedAssetRegistry_0.ref" -Raw).Trim()
 if($n -match '^CachedAssetRegistry_0_[A-Fa-f0-9]{32}\.bin$'){
 Copy-Item -LiteralPath "$cache\$n" -Destination "$dst\Intermediate\CachedAssetRegistry"
 [IO.File]::WriteAllText("$dst\Intermediate\CachedAssetRegistry\CachedAssetRegistry_0.ref",$n)}
}
$vc='C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Tools\MSVC\14.44.35207\bin\Hostx64\x64'
& python "$PSScriptRoot/probe_build.py"
if($LASTEXITCODE){exit $LASTEXITCODE}
Set-Location 'E:/Program Files (x86)/UE_5.8/Engine/Source'
if(!$LinkOnly){
 & "$vc\cl.exe" "@$PSScriptRoot\audit.rsp"|Tee-Object -FilePath "$PSScriptRoot/audit-cl.log"|Select-String 'error |warning '|Select-Object -Last 10
 if($LASTEXITCODE){exit $LASTEXITCODE}
}
if($CompileOnly){exit 0}
& "$vc\link.exe" "@$PSScriptRoot\isolated.rsp"|Tee-Object -FilePath "$PSScriptRoot/audit-link.log"|Select-Object -Last 9
exit $LASTEXITCODE
