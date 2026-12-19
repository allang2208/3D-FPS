$ErrorActionPreference='Stop'
$pistolSourceRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $pistolSourceRoot 'Work/PistolPairAudit_20261218'
$pistolSnapshot=Join-Path $work 'PlaybackHost'
if(!(Test-Path -LiteralPath "$pistolSnapshot/FPSGAME.uproject")){
New-Item -ItemType Directory -Path $pistolSnapshot | Out-Null
Copy-Item -LiteralPath "$pistolSourceRoot/FPSGAME.uproject" -Destination "$pistolSnapshot/FPSGAME.uproject"
Copy-Item -LiteralPath "$pistolSourceRoot/Config" -Destination "$pistolSnapshot/Config" -Recurse
New-Item -ItemType Directory -Path "$pistolSnapshot/Binaries/Win64" -Force | Out-Null
foreach($pistolBinary in Get-ChildItem -LiteralPath "$pistolSourceRoot/Binaries/Win64" -File) {
    if($pistolBinary.Name -ne 'UnrealEditor-FPSGAME.dll' -and $pistolBinary.Name -like 'UnrealEditor*' -and $pistolBinary.Extension -in @('.dll','.modules')) {
        Copy-Item -LiteralPath $pistolBinary.FullName -Destination "$pistolSnapshot/Binaries/Win64/$($pistolBinary.Name)"
    }
}
foreach($pistolPlugin in Get-ChildItem -LiteralPath "$pistolSourceRoot/Plugins" -Directory) {
    $pistolPluginCopy=Join-Path "$pistolSnapshot/Plugins" $pistolPlugin.Name
    New-Item -ItemType Directory -Path "$pistolPluginCopy/Binaries/Win64" -Force | Out-Null
    foreach($pistolDescriptor in Get-ChildItem -LiteralPath $pistolPlugin.FullName -Filter '*.uplugin' -File) {
        Copy-Item -LiteralPath $pistolDescriptor.FullName -Destination $pistolPluginCopy
    }
    foreach($pistolPluginBinary in Get-ChildItem -LiteralPath (Join-Path $pistolPlugin.FullName 'Binaries/Win64') -File -ErrorAction SilentlyContinue) {
        if($pistolPluginBinary.Extension -in @('.dll','.modules')){Copy-Item -LiteralPath $pistolPluginBinary.FullName -Destination "$pistolPluginCopy/Binaries/Win64"}
    }
    foreach($pistolFolder in @('Config','Resources','Shaders')) {
        $pistolPluginFolder=Join-Path $pistolPlugin.FullName $pistolFolder
        if(Test-Path -LiteralPath $pistolPluginFolder){Copy-Item -LiteralPath $pistolPluginFolder -Destination (Join-Path $pistolPluginCopy $pistolFolder) -Recurse}
    }
    $pistolPluginContent=Join-Path $pistolPlugin.FullName 'Content'
    if(Test-Path -LiteralPath $pistolPluginContent){New-Item -ItemType Junction -Path "$pistolPluginCopy/Content" -Target $pistolPluginContent | Out-Null}
}
New-Item -ItemType Junction -Path "$pistolSnapshot/Content" -Target "$pistolSourceRoot/Content" | Out-Null

}
if(!(Test-Path -LiteralPath "$pistolSnapshot/Shaders")){ Copy-Item -LiteralPath "$pistolSourceRoot/Shaders" -Destination "$pistolSnapshot/Shaders" -Recurse }
$compiler='C:/Program Files/Microsoft Visual Studio/2022/Community/VC/Tools/MSVC/14.44.35207/bin/Hostx64/x64/link.exe'
$target=Join-Path $pistolSnapshot 'Binaries/Win64/UnrealEditor-FPSGAME'
$original=Join-Path $pistolSourceRoot 'Intermediate/Build/Win64/x64/UnrealEditor/Development/FPSGAME/UnrealEditor-FPSGAME.dll.rsp'
$inputLines=Get-Content -LiteralPath $original
if(!($inputLines -match '^/OUT:') -or !($inputLines -match 'PistolThirdPersonReview\.cpp\.obj')){throw 'Expected editor link inputs missing'}
if((Get-Content "$work/compile_receipt.json" -Raw |ConvertFrom-Json).exit -ne 0){throw 'Waiting for compilation'}
if(Get-CimInstance Win32_Process -Filter "Name='dotnet.exe' OR Name='UnrealBuildTool.exe'" | Where-Object {$_.CommandLine -match 'UnrealBuildTool' -and $_.CommandLine -like '*FPSGAME*'}){throw 'Project build active'}
$rsp=Join-Path $work 'playback.rsp'
$clean=@($inputLines|Where-Object { $_ -notmatch '^/(OUT|PDB|IMPLIB|MAP|ILK|ERRORREPORT|DEBUG):' })
$clean+=@('/ERRORREPORT:NONE','/DEBUG:NONE',('/OUT:"'+$target+'.dll"'),('/IMPLIB:"'+$target+'.lib"'))
$clean | Set-Content $rsp -Encoding utf8
Push-Location 'E:/Program Files (x86)/UE_5.8/Engine/Source'
try{
    & $compiler "@$rsp" *> "$work/playback-link.log"
    $rc=$LASTEXITCODE
    Get-Content "$work/playback-link.log" -Tail 6
    if($rc -ne 0){throw "Isolated link failed $rc"}
}finally{Pop-Location}
Write-Output "Isolated runtime $pistolSnapshot"
