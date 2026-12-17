param([string]$Batch='B')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$homeDir='F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA47'
$UE=Join-Path $homeDir $Batch
$ref='F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36'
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
$names='01_DuskCourt','07_Threshold','05_InSitu','03_Chapter','04_Arcade'
$labels='斜向全景','入口轴线','铜环与碑身','刻度与镂空','石座浮雕'
for($i=0;$i -lt $names.Count;$i++){
    $n=$names[$i]
    if(!(Test-Path "$UE/$n.png")){continue}
    $im=[Drawing.Image]::FromFile("$ref/$n.png")
    $h=[int]([math]::Round(1024*$im.Height/$im.Width))
    $im.Dispose()
    New-CourtPlate 2060 ($h+51)
    $label=if($i -lt 3){'庭院'}else{'单体棚拍'}
    $g.DrawString("BLENDER    /    $label    ·    $($labels[$i])",$font,$ink,12,10)
    $g.DrawString("UE 5.8    /    T6 实机    ·    9496338",$font,$gold,1048,10)
    Add-CourtShot "$ref/$n.png" 0 51 1024 $h
    Add-CourtShot "$UE/$n.png" 1036 51 1024 $h
    Save-CourtPlate "Compare_$n"
}
$roomNames='月光骸骨庭院','哭泣荆棘回廊','沉陷圣泉迷苑','棘钟石碑广场','低语界碑花园','黑曜日晷中庭'
$seeds=9496338,73109,32861,381107,2048971,7654321
foreach($type in 'Rooms','Seeds'){
    New-CourtPlate 1944 1050
    $ready=$true
    for($i=0;$i -lt 6;$i++){
        $x=($i%3)*652
        $y=[math]::Floor($i/3)*525
        $n="T$($i+1)"
        if($type -eq 'Rooms'){$file="Seed9496338_$n";$label="$n    $($roomNames[$i])"}
        else{$file="Seed$($seeds[$i])_T6";$label="T6    /    $($seeds[$i])"}
        if(!(Test-Path "$UE/$file.png")){$ready=$false;break}
        $g.DrawString($label,$font,$gold,($x+8),($y+6))
        Add-CourtShot "$UE/$file.png" $x ($y+41) 640 480
    }
    if($ready){Save-CourtPlate $type}else{$g.Dispose();$plate.Dispose()}
}
$font.Dispose();$ink.Dispose();$gold.Dispose()
