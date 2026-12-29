# One queue lease covers writing the independent package and reading back from disk.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Take,
    [Parameter(Mandatory)][ValidateSet('Cover42','Cover46','Cover48','Cover54')][string]$Cut,
    [switch]$InWindow
)
$ErrorActionPreference='Stop'
$project=(Get-Item "$PSScriptRoot/../../../..").FullName
$build="$project/Tools/Build"
$ward="$project/Content/Characters/ModularOutfit20260924/Wardrobe20261226"
$source="$ward/Contact27/Hip02/SK_Blue_Kaitlin_owner.uasset"
$outFile="$ward/KaitlinHem01/SK_Blue_Kaitlin_Owner_$Cut.uasset"
$run="$project/Work/BlueMageCuffR3/$Take"
if((Test-Path -LiteralPath $outFile) -or (Test-Path -LiteralPath $run)){throw 'Keep prior asset and measurements. No overwrite.'}
if(!$InWindow){
    $pinned=@{}
    foreach($file in @($source,$PSCommandPath,"$PSScriptRoot/run.ps1","$project/Source/FPSGAME/Development/KaitlinHemStudy.inl","$project/Source/FPSGAME/Development/ViewClothTiming.inl")){
        $pinned[$file]=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    }
    & "$build/Invoke-QueuedTask.ps1" -Kind Commandlet -ScriptPath $PSCommandPath -Parameters @{Take=$Take;Cut=$Cut;InWindow=$true} -InputHashes $pinned -Label "Kaitlin Blue Hem build and read $Take" -AssetMutex -RequiredMB 10000
    exit $LASTEXITCODE
}
. "$build/BuildWindow.ps1"
if(!(Get-FpsV3Parent)){throw 'Missing parent ticket'}
$author=New-Item -ItemType Directory -Path "$project/Work/KaitlinHem/$Take" -ErrorAction Stop
$options=@('-run=BlueCuffReview',"-BuildKaitlinHem=$Cut",'-NoLiveCoding','-NoAssetRegistryCacheWrite','-NoSound','-NoTurnkey','-NoAutoSDK','-Multiprocess','-stdout','-FullStdOutLogOutput')
& "$build/Invoke-UEHeavy.ps1" -CommandletArguments $options -OutputPath (Join-Path $author.FullName 'save.log') -AssetMutex -AllEditors
if($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $outFile)){throw 'Candidate did not save'}
$hashes=Get-FileHash -LiteralPath $source,$outFile -Algorithm SHA256
$hashes | Select-Object Path,Hash | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $author.FullName 'asset-hashes.json') -Encoding utf8
& "$PSScriptRoot/run.ps1" -Take $Take -Mode Compare -Cut $Cut -Rounds 4
if($LASTEXITCODE -ne 0){throw 'Readback failed'}
foreach($entry in $hashes){
    if((Get-FileHash -LiteralPath $entry.Path -Algorithm SHA256).Hash -cne $entry.Hash){throw 'Package changed during measurement'}
}
exit 0
