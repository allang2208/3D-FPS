param([ValidateSet('make','reload')][string]$Mode='make',[switch]$Lining)
$ErrorActionPreference='Stop'
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:WARD_CLOSE_STAGE=$Mode
$P=(Resolve-Path "$PSScriptRoot/../../../..").Path
$workRoot="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry"
$source="$workRoot/NativeHost"
$private="$workRoot/Close27/HostR2"
$recipe='close_stage.py'
$engineScript='close_edit.py'
if($Lining){
    $private="$workRoot/Close27/HostLining2"
    $recipe='close_lining.py'
    $engineScript='close_lining_ue.py'
}
if($Mode -eq 'make'){
    & "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" "$PSScriptRoot/$recipe"
    if($LASTEXITCODE){throw 'scoped stage'}
    foreach($dir in @('Binaries/Win64','Config')){
        $dest="$private/$dir"
        New-Item -ItemType Directory -Path $dest -Force|Out-Null
        foreach($entry in (Get-ChildItem -LiteralPath "$source/$dir" -File)){
            if($entry.Extension -in '.dll','.modules','.ini'){Copy-Item -LiteralPath $entry.FullName -Destination $dest -Force}
        }
    }
    Copy-Item -LiteralPath "$source/FPSGAME.uproject" -Destination $private -Force
    foreach($dir in @('Shaders','Plugins','Content/AsianMale_Jason','Content/ColdSteelData','Content/Characters/KaitlinPlayer20261023')){
        if(!(Test-Path -LiteralPath "$private/$dir")){New-Item -ItemType Junction -Path "$private/$dir" -Target "$P/$dir"|Out-Null}
    }
    function Mount-ReadOnlyDependencies([string]$Relative){
        foreach($dir in (Get-ChildItem -LiteralPath "$P/$Relative" -Directory)){
            $child="$Relative/$($dir.Name)"
            if(!(Test-Path -LiteralPath "$private/$child")){
                New-Item -ItemType Junction -Path "$private/$child" -Target $dir.FullName |Out-Null
            }elseif(!((Get-Item -LiteralPath "$private/$child").Attributes -band [IO.FileAttributes]::ReparsePoint)){
                Mount-ReadOnlyDependencies $child
            }
        }
    }
    Mount-ReadOnlyDependencies 'Content'
}
$exe=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$cache=Join-Path (Split-Path $env:FPS_ART_PRODUCTION) 'Caches/DerivedDataCache'
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne()}catch [System.Threading.AbandonedMutexException]{$held=$true}
    $log="$workRoot/Close27/$Mode-$(Get-Date -Format yyyyMMdd-HHmmss).log"
    Write-Output $log
    & $exe "$private/FPSGAME.uproject" /Engine/Maps/Entry -run=pythonscript "-script=$PSScriptRoot/$engineScript" -NullRHI -NoShaderCompile -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoPythonPipInstall -NoCrashDialog "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[/Script/Engine.AnimationSettings]:bTickAnimationOnSkeletalMeshInit=True" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" "-abslog=$log" -stdout -FullStdOutLogOutput |ForEach-Object{if($_ -match 'CARRY_|LogPython: Error|Fatal error|LogTemp: Error'){Write-Output $_}}
    if($LASTEXITCODE){throw "Private asset batch stopped, see $log"}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
