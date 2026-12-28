[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$data=if ($env:FPS_ART_DATA) {$env:FPS_ART_DATA} else {'F:/FPSGAMEData'}
$folder=Join-Path $data 'ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227/Game_R8'
$env:FPSGAME_AUDIO_IMPORT_SPEC=Join-Path $folder 'import.json'
$env:FPSGAME_AUDIO_IMPORT_RECEIPT=Join-Path $folder 'published.json'
& "$project/Tools/Build/Invoke-UEPython.ps1" -ScriptPath "$project/Tools/AudioPipeline/import_audio_ue.py" -Options @('-NullRHI','-stdout','-FullStdOutLogOutput',"-abslog=$folder/import.log") -OutputPath "$folder/console.log"
exit $LASTEXITCODE
