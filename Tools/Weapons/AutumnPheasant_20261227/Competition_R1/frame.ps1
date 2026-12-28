$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$art=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$template=Join-Path $art 'AutumnPheasant_20261227/Icons_R2/Source/725_EmptyFrame.png'
$refs=@(Get-ChildItem -LiteralPath "$PSHOME/ref" -Filter '*.dll'|Select-Object -ExpandProperty FullName)
$refs+=@([Drawing.Bitmap].Assembly.Location)
foreach($f in 'System.Private.Windows.Core.dll','System.Private.Windows.GdiPlus.dll','System.Windows.Extensions.dll'){
    $p=Join-Path $PSHOME $f
    if (Test-Path -LiteralPath $p){$refs+=$p}
}
Add-Type -Path "$PSScriptRoot/../Icons_R2/Plate.cs" -ReferencedAssemblies $refs
[AP725Plate]::BuildFromEmptyFrame($template,(Join-Path $root 'Work/AutumnPheasant_20261227/Competition_R1/Source'))
