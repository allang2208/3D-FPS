param([string]$Root='F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/PlayerR2_20261226',[string]$Version='R2')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$dest=Join-Path $Root "Compare_$Version"
New-Item -ItemType Directory -Path $dest -Force | Out-Null
function New-SummarySheet([string]$Name,[int]$w,[int]$h,[int]$cols,[string[]]$Keys){
    $rows=[int][math]::Ceiling($Keys.Length/$cols)
    $img=[Drawing.Bitmap]::new(($w+4)*$cols,($h+34)*$rows)
    $g=[Drawing.Graphics]::FromImage($img)
    $g.Clear([Drawing.ColorTranslator]::FromHtml('#131b21'))
    $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $font=[Drawing.Font]::new('Segoe UI',16,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
    for($i=0;$i -lt $Keys.Length;$i++){
        $fn="$Root/$Version/"+$Keys[$i]+'.png'
        $x=($i%$cols)*($w+4)
        $y=[int][Math]::Floor($i/$cols)*($h+34)
        $sub=[Drawing.Image]::FromFile($fn)
        $g.DrawImage($sub,[Drawing.Rectangle]::new($x,$y,$w,$h));$sub.Dispose()
        $g.DrawString($Keys[$i],$font,[Drawing.Brushes]::White,($x+8),($y+$h+4))
    }
    $font.Dispose();$g.Dispose()
    $img.Save("$dest/$Name.png",[Drawing.Imaging.ImageFormat]::Png);$img.Dispose()
}
$catalog=Get-Content "$Root/Before/arms_assets.json" -Raw | ConvertFrom-Json -AsHashtable
$arms=@();$weapons=@()
foreach($rig in ($catalog.Keys | Sort-Object)){
    if($rig -cne 'Body'){$weapons+=($rig+'_Eye')}
    if(!$rig.EndsWith('_r')){$arms+=($rig+'_l')}
    if(!$rig.EndsWith('_l')){$arms+=($rig+'_r')}
}
$weapons+='Super90MW22_Eye'
New-SummarySheet 'Set_A' 384 256 4 $arms[0..23]
New-SummarySheet 'Set_B' 384 256 4 $arms[24..43]
New-SummarySheet 'InHand' 416 234 4 $weapons
New-SummarySheet 'Knees' 456 304 2 @('Tucked_Boot_Unarmed_Idle_0','Tucked_Standard_Unarmed_Idle_0','Tucked_Boot_Unarmed_Idle_1','Tucked_Standard_Unarmed_Idle_1','Tucked_Boot_Unarmed_Idle_2','Tucked_Standard_Unarmed_Idle_2','Tucked_Boot_Crouch_Idle_0','Tucked_Standard_Crouch_Idle_0','Tucked_Boot_Unarmed_Jog_Fwd_0','Tucked_Standard_Unarmed_Jog_Fwd_0')
