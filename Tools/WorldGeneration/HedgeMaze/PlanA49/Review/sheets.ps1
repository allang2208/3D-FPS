param([string]$Batch='Live')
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


function Save-SceneSet([string]$Name,[string[]]$Shots,[string[]]$Titles,[int]$Cols){
    $w=832; $h=468
    $width=$Cols*($w+12)-12
    $height=[int]([math]::Ceiling($Shots.Length/$Cols)*($h+56))
    New-CourtPlate $width $height
    for($i=0;$i -lt $Shots.Length;$i++){
        $x=($i%$Cols)*($w+12)
        $y=[math]::Floor($i/$Cols)*($h+56)
        $g.DrawString($Titles[$i],$font,$gold,($x+10),($y+9))
        Add-CourtShot "$UE/$($Shots[$i]).png" $x ($y+46) $w $h
    }
    Save-CourtPlate $Name
}
Save-SceneSet "Themes" @("9496338_T1","9496338_T2","9496338_T3","9496338_T4","9496338_T5","9496338_T6") @("T1　月光骸骨庭院","T2　哭泣荆棘回廊","T3　沉陷圣泉迷苑","T4　棘钟石碑广场","T5　低语界碑花园","T6　黑曜日晷中庭") 2
$seeds=@(9496338,73109,32861,2048971,7654321)
foreach($s in $seeds){
    Save-SceneSet "View_$s" @("${s}_Portal","${s}_Corner","${s}_Pillar","${s}_Corridor") @("封顶藤门　/　$s","墙角　/　$s","石柱两侧　/　$s","通道　/　$s") 2
}
$font.Dispose();$ink.Dispose();$gold.Dispose()
