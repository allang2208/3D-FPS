param([Parameter(Mandatory)][string]$Source,[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$batch=(Resolve-Path "$Source/..").Path
$work=Join-Path $root 'Work/QBZ191TacticalSeat_20261219'
$receipt=Get-Content -Raw -LiteralPath "$batch/published.json"|ConvertFrom-Json
$lamps=@($receipt.files|Where-Object {$_.rel -match '^Weapons/TacticalDevices20260913/DualFit20261008/QBZ191/SM_flashlight_[12]\.uasset$'})
if($lamps.Count -ne 2){throw 'Expected both QBZ191 light packages'}
while($true){
    $owner=Get-CimInstance Win32_Process -Filter "Name like 'UnrealEditor%'" | Where-Object {$_.CommandLine -match 'FPSGAME.uproject'}
    if(!$owner){break}
    if($owner|Where-Object {$_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -notmatch '-game|-run=|-ExecutePythonScript='}){throw 'Interactive editor open'}
    Start-Sleep -Seconds 8
}
foreach($lamp in $lamps){
    if((Get-FileHash -LiteralPath $lamp.target).Hash -ne $lamp.replacement){throw 'Live light changed, leave it intact'}
}
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$root/FPSGAME.uproject" '-run=ColdSteelWeaponIconCatalog' '-FinishQBZ191Lights' '-nullrhi' '-NoShaderCompile' '-NoSound' '-unattended' '-NoSplash' '-NoP4' '-NoLiveCoding' '-NoAutoSave' "-abslog=$work/finish_lights.log" '-stdout' *> "$work/finish_lights-console.log"
if($LASTEXITCODE -ne 0){throw "Tangent processing returned $LASTEXITCODE"}
foreach($lamp in $lamps){
    $lamp | Add-Member -NotePropertyName imported -NotePropertyValue $lamp.replacement
    $lamp.replacement=(Get-FileHash -LiteralPath $lamp.target).Hash
}
$receipt|Add-Member -NotePropertyName light_basis_finished -NotePropertyValue (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
$receipt|ConvertTo-Json -Depth 6 |Set-Content -LiteralPath "$batch/final.json" -Encoding utf8
Select-String -Path "$work/finish_lights.log" -Pattern 'QBZ191_LIGHT_(BASIS|COMPLETE)'|ForEach-Object {$_.Line}
