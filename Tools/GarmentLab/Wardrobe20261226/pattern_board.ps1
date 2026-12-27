$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$root='F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Folio'
$data=Get-Content "$p/Content/ColdSteelData/tailoring-recipes.json" -Raw|ConvertFrom-Json -AsHashtable
$items=Get-Content "$p/Content/ColdSteelData/items.json" -Raw|ConvertFrom-Json -AsHashtable
$recipes=@($data.recipes|Where-Object {$_.armorSet -eq 'priestess_guard'})
if($recipes.Count -ne 5){throw 'Expected five registered tailoring patterns'}
$bitmap=[Drawing.Bitmap]::new(1560,514)
$g=[Drawing.Graphics]::FromImage($bitmap)
$g.Clear([Drawing.Color]::FromArgb(25,33,40))
$g.SmoothingMode=[Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$fg=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(240,227,198))
$dim=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(186,202,211))
$tile=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(49,63,73))
$cut=[Drawing.Pen]::new([Drawing.Color]::FromArgb(255,216,135),2.4)
$grid=[Drawing.Pen]::new([Drawing.Color]::FromArgb(61,78,89),1)
$small=[Drawing.Font]::new('Microsoft YaHei',11)
$title=[Drawing.Font]::new('Microsoft YaHei',17,[Drawing.FontStyle]::Bold)
$sub=[Drawing.Font]::new('Microsoft YaHei',13,[Drawing.FontStyle]::Bold)
$g.DrawString('密陵守卫重铠    /    裁缝工作台    ·    大师',$title,$fg,28,18)
$g.DrawString('图样来自正式配方      每件 70 秒     |     轮廓容差 1.4%     |     最低覆盖 85%     |     及格 55 分',$small,$dim,827,29)
for($i=0;$i -lt 5;$i++){
    $v=$recipes[$i];$x=30+302*$i;$y=85;$size=290
    $g.FillRectangle($tile,$x,$y,$size,$size)
    for($j=1;$j -lt 10;$j++){
        $g.DrawLine($grid,$x+$j*29,$y,$x+$j*29,$y+$size)
        $g.DrawLine($grid,$x,$y+$j*29,$x+$size,$y+$j*29)
    }
    $icon=[Drawing.Image]::FromFile("$p/Content/ColdSteelData/"+$items[$v.output].ue_icon)
    $box=$v.iconBox
    $rc=[Drawing.RectangleF]::new(($x+$box[0]*$size),($y+$box[1]*$size),($box[2]*$size),($box[3]*$size))
    $g.DrawImage($icon,$rc);$icon.Dispose()
    $pts=[Drawing.PointF[]]@($v.outline|ForEach-Object {[Drawing.PointF]::new(($x+$_[0]*$size),($y+$_[1]*$size))})
    $g.DrawPolygon($cut,$pts)
    foreach($pt in $pts){$g.FillEllipse($fg,($pt.X-1.9),($pt.Y-1.9),3.8,3.8)}
    $g.DrawString(('0'+($i+1)+'   '+$v.name),$sub,$fg,[single]$x,388)
    $label="金属锭 ×$($v.metal_count)    皮革 ×$($v.leather_count)    面料 ×1"
    if($v.inputs.Count){$label+='    魔晶矿 ×1'}
    $g.DrawString($label,$small,$dim,[single]$x,425)
}
$g.DrawString('整套共需     金属锭 ×20     皮革 ×11     面料 ×5     魔晶矿 ×1',$sub,$fg,28,469)
$g.DrawString('金色线条为实际裁剪轨迹     /     按配置绘制',$small,$dim,1240,474)
$bitmap.Save("$root/Cutting.png",[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose();$bitmap.Dispose()
