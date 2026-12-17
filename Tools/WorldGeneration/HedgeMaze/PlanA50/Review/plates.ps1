param([string]$Batch='Day')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$homeDir='F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA50'
$UE=Join-Path $homeDir $Batch

$font=[System.Drawing.Font]::new('Microsoft YaHei UI',21,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
$ink=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(230,233,230))
$gold=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(230,195,132))
function New-CourtPlate([int]$width,[int]$height){
    $script:plate=[Drawing.Bitmap]::new($width,$height)
    $script:g=[Drawing.Graphics]::FromImage($script:plate)
    $script:g.Clear([Drawing.Color]::FromArgb(19,25,28))
    $script:g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $script:g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
}
function Add-CourtShot([string]$path,[int]$x,[int]$y,[int]$w,[int]$h){
    $im=[Drawing.Image]::FromFile($path)
    try {
        $vh=[Math]::Min($im.Height,[int][math]::Round($im.Width*$h/$w))
        $src=[Drawing.Rectangle]::new(0,[int](($im.Height-$vh)/2),$im.Width,$vh)
        $g.DrawImage($im,[Drawing.Rectangle]::new($x,$y,$w,$h),$src,[Drawing.GraphicsUnit]::Pixel)
    } finally {$im.Dispose()}
}
function Save-CourtPlate([string]$name){
    $g.Dispose()
    $plate.Save("$UE/$name.png",[Drawing.Imaging.ImageFormat]::Png)
    $plate.Dispose()
}


$before="F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49/Final$Batch"
function Add-CanopyDetail([string]$file,[int]$y){
    $im=[Drawing.Image]::FromFile($file)
    try{
        if($im.Width -ne 1920 -or $im.Height -ne 1080){throw 'Unexpected screenshot size'}
        $g.DrawImage($im,[Drawing.Rectangle]::new(0,$y,1650,610),[Drawing.Rectangle]::new(0,48,1650,610),[Drawing.GraphicsUnit]::Pixel)
    }finally{$im.Dispose()}
}
$hr=if($Batch -eq 'Day'){'14:00'}else{'17:00'}
New-CourtPlate 1650 1320
$g.DrawString("V49    /    原墙顶    ·    $hr",$font,$ink,16,8)
Add-CanopyDetail "$before/Far_V49.png" 50
$g.DrawString("V50    /    重组垂藤    ·    $hr",$font,$gold,16,668)
Add-CanopyDetail "$UE/Far_V50.png" 710
Save-CourtPlate "UpperEdge"
$ids='CrownDetail','Portal','Corridor','Corner'
$titles='墙顶近看','藤门上沿','通道与石柱','内转角'
New-CourtPlate 1932 1184
for($i=0;$i -lt $ids.Count;$i++){
    $x=($i%2)*972
    $y=[Math]::Floor($i/2)*592
    $g.DrawString($titles[$i],$font,$gold,($x+10),($y+9))
    Add-CourtShot "$UE/$($ids[$i])_V50.png" $x ($y+46) 960 540
}
Save-CourtPlate "Details"
$font.Dispose();$ink.Dispose();$gold.Dispose()
