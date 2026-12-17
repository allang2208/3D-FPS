param([string]$Batch='Day')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$homeDir='F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA49'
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

$names='Near','Middle','Court','Far','Raking','Portal','Corridor','Pillar','Corner'
$labels='近景   1.39 m','中景   5.76 m','中庭   12.64 m','远景   20.65 m','掠视   0.78 m','藤门上沿','通道纵深','石柱两侧','内转角'
for($i=0;$i -lt $names.Count;$i++){
    $n=$names[$i]
    $label=$labels[$i]
    if(!(Test-Path "$UE/${n}_V49.png")){continue}
    New-CourtPlate 2572 776
    $g.DrawString("V48    /    $label",$font,$ink,14,13)
    $g.DrawString("V49    /    $label",$font,$gold,1307,13)
    Add-CourtShot "$UE/${n}_V48.png" 0 56 1280 720
    Add-CourtShot "$UE/${n}_V49.png" 1292 56 1280 720
    Save-CourtPlate "Compare_$n"
}
$font.Dispose();$ink.Dispose();$gold.Dispose()
