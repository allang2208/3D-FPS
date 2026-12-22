param([string]$Folder,[string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',[switch]$Movie)
$ErrorActionPreference='Stop'
$w=$Folder
$env:DN_WORK=$Folder
function Write-DressRender([string]$Target,[int]$Width,[int]$Samples,[string[]]$Views){
 $argsB=@('--background','--factory-startup','-t','5')
 if($Target -eq 'Loops'){$argsB+="$w/Author/DrownedNun_R4.blend"}
 & $Blender @argsB --python-exit-code 1 --python "$PSScriptRoot/studio.py" -- "$w/Review/$Target" $Width $Samples @Views *> "$w/Logs/$Target.log"
 if($LASTEXITCODE){Get-Content "$w/Logs/$Target.log" -Tail 13;throw "Rendering $Target"}
 Write-Output "Rendered $Target"
}
Write-DressRender Board 2250 20 @('Plate')
Write-DressRender R4 1152 15 @('Front','Back','ThreeQuarter','Fibre','Embroidery','Waist','Hand','Hem','Sleeve','Clasp')
Write-DressRender R3 1152 15 @('Front','Back','ThreeQuarter','Fibre','Embroidery','Waist','Hand','Hem','Sleeve','Clasp')
Write-DressRender Loops 1400 13 @('Front','ThreeQuarter','Waist')
if($Movie){
 Write-DressRender Turn 768 5 @('Turn')
 & "$PSScriptRoot/encode.ps1" -Folder $w -Root $env:GARMENTLAB
}
