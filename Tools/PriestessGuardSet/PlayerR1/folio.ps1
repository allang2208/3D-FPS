param([switch]$PublishOnly)
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$env:FPS_ART_PRODUCTION='F:/FPSGAMEData/ArtProduction'
$env:PYTHONDONTWRITEBYTECODE='1'
$batch="$env:FPS_ART_PRODUCTION/PriestessGuardSet20261222/PlayerR1"
$author="$batch/GuardFolioHost"
$cache=Join-Path (Split-Path $env:FPS_ART_PRODUCTION) 'Caches/DerivedDataCache'
$cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if(!$PublishOnly){
    New-Item -ItemType Directory -Path "$author/Content","$author/Config" -Force | Out-Null
    @{'FileVersion'=3;EngineAssociation='5.8';Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true})} | ConvertTo-Json -Depth 4 | Set-Content "$author/GuardFolioHost.uproject" -Encoding utf8
    $log="$batch/art_$(Get-Date -Format yyyyMMdd_HHmmss).log"
    Write-Output $log
    & $cmd "$author/GuardFolioHost.uproject" -run=pythonscript "-script=$PSScriptRoot/art.py" -nullrhi -unattended -nosplash -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoShaderCompile -NoPythonPipInstall "-abslog=$log" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'PG_PLAYER|Traceback|Python: Error|Fatal error'){Write-Output $_}}
    if($LASTEXITCODE){throw "Art authoring stopped. See $log"}
}
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
    try {$held=$gate.WaitOne()} catch [System.Threading.AbandonedMutexException] {$held=$true}
    $manifest=Get-Content "$batch/art_host.json" -Raw | ConvertFrom-Json -AsHashtable
    foreach($ref in $manifest.Keys){
        if($ref -cnotmatch '^/Game/(Items/EquipmentBlueprint/Pages/Heavy/T_Workshop_(ue_priestess_guard_(helmet|cuirass|legs|gauntlets|boots)|set_priestess_guard)|Characters/ModularOutfit20260924/PriestessGuardSet20261222/Icons/T_PG_(Helmet|Cuirass|Legs|Gauntlets|Boots))$'){throw $ref}
        $leaf=$ref.Substring(6)
        foreach($suffix in @('.ubulk','.uexp','.uasset')){
            $from="$author/Content/$leaf$suffix"
            if($suffix -ne '.uasset' -and !(Test-Path -LiteralPath $from)){continue}
            $dest="$p/Content/$leaf$suffix"
            $hash=(Get-FileHash -LiteralPath $from).Hash
            if(Test-Path -LiteralPath $dest){
                if((Get-FileHash -LiteralPath $dest).Hash -ne $hash){throw "Existing package protected $dest"}
            }else{
                New-Item -ItemType Directory -Path (Split-Path $dest) -Force | Out-Null
                [IO.File]::Copy($from,$dest,$false)
            }
            $manifest[$ref][$suffix]=$hash
        }
    }
    $manifest | ConvertTo-Json -Depth 6 | Set-Content "$batch/art.json" -Encoding utf8
    Write-Output "Published $($manifest.Count) UI textures"
}finally{
    if($held){$gate.ReleaseMutex()}
    $gate.Dispose()
}
