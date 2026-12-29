[CmdletBinding()]
param(
 [Parameter(Mandatory)][ValidateSet('Inspect','Dry','Studio','Compare','Reload','Control')][string]$Mode,
 [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Batch,
 [ValidatePattern('^R[0-9]+$')][string]$Version='R01',
 [ValidateRange(2,8)][int]$Rounds=3,
 [switch]$Admitted
)
$ErrorActionPreference='Stop'
$project=(Get-Item "$PSScriptRoot/../../../..").FullName
$tools="$project/Tools/Build"
$work="$project/Work/KaitlinPanelRetopo/$Batch"
$dir="$project/Content/Characters/ModularOutfit20260924/Wardrobe20261226/PanelRetopo/$Version"
$review="$project/Work/BlueMageCuffR3/$Batch"
$base=@('-run=BlueCuffReview','-AllowCommandletRendering','-d3d12','-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoTurnkey','-NoAutoSDK','-Multiprocess','-stdout','-FullStdOutLogOutput','-NoVSync')
if($Mode -eq 'Inspect'){
    $null=New-Item -ItemType Directory -Path $work -ErrorAction Stop
    & "$tools/Invoke-UEHeavy.ps1" -CommandletArguments ($base+@("-KaitlinPanel=Inspect","-PanelBatch=$Batch")) -OutputPath "$work/inspect.log" -ReadOnlyReview -AssetMutex -AllEditors
    exit $LASTEXITCODE
}
if($Mode -in 'Studio','Dry'){
    if(Test-Path -LiteralPath $dir){throw "Preserve existing package folder $dir"}
    foreach($key in 'BlueOwner','BlueWorld','GuardOwner','GuardWorld'){
        if(!(Test-Path -LiteralPath "$work/$key.patch")){throw "Missing $key patch"}
    }
    if((Test-Path -LiteralPath "$work/build.log") -or (Test-Path -LiteralPath "$work/dry.log")){throw 'Keep prior measurements. Use a new batch.'}
}
if($Mode -eq 'Dry'){
    & "$tools/Invoke-UEHeavy.ps1" -CommandletArguments ($base+@("-KaitlinPanel=Dry","-PanelBatch=$Batch","-PanelVersion=$Version")) -OutputPath "$work/dry.log" -ReadOnlyReview -AssetMutex -AllEditors
    exit $LASTEXITCODE
}
if($Mode -eq 'Studio'){
    if(!$Admitted){
        $pins=@{}
        $inputs=@("$project/Source/FPSGAME/Development/KaitlinPanelRetopo.cpp","$project/Source/FPSGAME/Development/ViewClothTiming.inl","$project/Source/FPSGAME/Development/PanelRetopoEvidence.inl",$PSCommandPath,"$work/input.json")
        foreach($s in (Get-Content -LiteralPath "$work/input.json" -Raw|ConvertFrom-Json)){
            $pins["$project/Content/$($s.package).uasset"]=$s.sha256.ToUpperInvariant()
            $inputs+="$work/$($s.key).patch"
        }
        foreach($file in $inputs){$pins[$file]=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash}
        & "$tools/Invoke-QueuedTask.ps1" -Kind Commandlet -ScriptPath $PSCommandPath -Parameters @{Mode=$Mode;Batch=$Batch;Version=$Version;Rounds=$Rounds;Admitted=$true} -Label "Kaitlin panel $Batch build reload compare" -InputHashes $pins -AssetMutex -RequiredMB 10240
        exit $LASTEXITCODE
    }
    . "$tools/BuildWindow.ps1"
    if(!(Get-FpsV3Parent)){throw 'Missing parent ticket'}
    & "$tools/Invoke-UEHeavy.ps1" -CommandletArguments ($base+@("-KaitlinPanel=Build","-PanelBatch=$Batch","-PanelVersion=$Version")) -OutputPath "$work/build.log" -AssetMutex -AllEditors
    if($LASTEXITCODE){throw 'Candidate build failed'}
    $created=@(Get-ChildItem -LiteralPath $dir -Filter '*.uasset' -File)
    if($created.Count -ne 4){throw 'Missing output'}
    $created | Get-FileHash -Algorithm SHA256 | Select-Object Path,Hash | ConvertTo-Json | Set-Content -LiteralPath "$work/saved.json" -Encoding utf8
}
if($Mode -in 'Reload','Studio'){
    if($Mode -eq 'Reload'){$null=New-Item -ItemType Directory -Path $work -ErrorAction Stop}
    & "$tools/Invoke-UEHeavy.ps1" -CommandletArguments ($base+@("-KaitlinPanel=Read","-PanelBatch=$Batch","-PanelVersion=$Version")) -OutputPath "$work/reload.log" -ReadOnlyReview -AssetMutex -AllEditors
    if($LASTEXITCODE){throw 'Candidate readback failed'}
    if($Mode -eq 'Reload'){exit 0}
}
$null=New-Item -ItemType Directory -Path $review -ErrorAction Stop
$opts=$base+@("-CuffDir=$Batch",'-PerfOnly','-CuffPerfR3','-ViewClothCost','-ReloadOnly',"-ClothRounds=$Rounds","-PanelCompare=$Version",'-EV=0.25')
if($Mode -eq 'Control'){$opts+=@('-PanelControl','-ClothCpuOnly')}
$opts|ConvertTo-Json | Set-Content -LiteralPath "$review/capture.json" -Encoding utf8
& "$tools/Invoke-UEHeavy.ps1" -CommandletArguments $opts -OutputPath "$review/render.log" -ReadOnlyReview -AssetMutex -AllEditors
exit $LASTEXITCODE
