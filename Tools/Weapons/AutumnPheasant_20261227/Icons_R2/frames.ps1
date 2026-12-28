$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$w=Join-Path $project 'Work/AutumnPheasant_20261227/Icons_R2/Source'
$master=Join-Path $project 'SourceAssets/FirearmFramedIcons20260930/muzzle_brake_framed_v2.png'
$refs=@(Get-ChildItem -LiteralPath "$PSHOME/ref" -Filter '*.dll' | Select-Object -ExpandProperty FullName)
$refs+=@([Drawing.Bitmap].Assembly.Location)
foreach($f in @('System.Drawing.Common.dll','System.Private.Windows.Core.dll','System.Private.Windows.GdiPlus.dll','System.Windows.Extensions.dll','System.Drawing.Primitives.dll')){
    $path=Join-Path $PSHOME $f
    if((Test-Path -LiteralPath $path) -and ($refs -notcontains $path) -and ($f -ne 'System.Drawing.Primitives.dll')) {$refs+=$path}
}
Add-Type -Path "$PSScriptRoot/Plate.cs" -ReferencedAssemblies $refs
[AP725Plate]::Build($master,$w)
