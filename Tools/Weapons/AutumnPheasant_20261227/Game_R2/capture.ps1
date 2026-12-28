# Yield the work window between independent captures.
param([string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$here=$PSScriptRoot
$p=(Resolve-Path -LiteralPath "$here/../../../..").Path
. "$p/Tools/Build/BuildWindow.ps1"
$w=Join-Path $p 'Work/AutumnPheasant_20261227/Game_R2'
$cmdlet=Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
foreach ($part in 'Review','FactoryDesk','Desk') {
    $receipt=Invoke-FpsV3Queue -Kind Review -Key "AP725 $part" -Label "AP725 $part" -MergeSeconds 0 -RequiredMB 8192 -AssetMutex -Work {
    param($jobInfo)
    $build=[IO.File]::ReadAllText("$w/build.json")|ConvertFrom-Json
    if ($build.State -ne 'Succeeded' -or !(Test-Path -LiteralPath "$w/Source/saved_ue.json")) {throw '725 needs a completed editor build and mesh import.'}
    $shared=@("$p/FPSGAME.uproject",'/Engine/Maps/Entry','-AllowCommandletRendering','-RenderOffscreen','-d3d12','-unattended','-nosplash','-nop4','-nosound','-Multiprocess','-NoAssetRegistryCacheWrite')
        if(@(Get-FpsV2Blocker).Count){ throw "Engine occupied before $part. No process was stopped." }
        $argsPart=if($part -eq 'Review'){
            @('-run=ColdSteelWeaponIconCatalog','-Definition=ue_725',"-BatchFile=$w/batch.txt","-OutputDirectory=$w/Review")
        }else{
            $options=@('-run=ArtisanStageReview','-Desk','-DebugDesk','-AnchorReview','-AnchorItem=ue_725','-Review725','-DeskWidth=1920','-DeskHeight=1080',"-Output=$w/Review/$part")
            if($part -eq 'Desk') {$options+=@('-ReviewOptic=panoramic_red_dot','-ReviewTactical=blessed_laser')}
            $options
        }
        $log="$w/$part-$($jobInfo.Id).log"
        Write-Host "725 capture $log"
        $paramsForUE=$shared+$argsPart+@("-abslog=$log")
        & $cmdlet @paramsForUE *> "$log.stdout"
        $code=$LASTEXITCODE
        if($code -ne 0) {return [ordered]@{State='CaptureFailed';ExitCode=$code;Detail=$part;Log=$log}}
    return [ordered]@{State='Succeeded';ExitCode=0;Log=$log}
    }
    if ($receipt.ExitCode -ne 0) {throw "Capture $($receipt.State) $($receipt.Detail) $($receipt.Log)"}
}
