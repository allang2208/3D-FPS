$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$dir=Join-Path $root 'Work/AutumnPheasant_20261227/Modern_R2/Review'
function New-StockPlateText([string] $str,[int] $x,[int] $y,[int] $size,[string] $face,[string] $color,[bool] $right=$false){
    $font=[Drawing.Font]::new($face,$size,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
    $brush=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($color))
    if($right){$x-=$canvas.MeasureString($str,$font).Width}
    $canvas.DrawString($str,$font,$brush,[single]$x,[single]$y)
    $brush.Dispose()
    $font.Dispose()
}
$ink='#F0EADB'
$gold='#DFB375'
$fog='#AFC1C5'
$sheet=[Drawing.Bitmap]::new(3476,2930)
$canvas=[Drawing.Graphics]::FromImage($sheet)
$canvas.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$canvas.Clear([Drawing.ColorTranslator]::FromHtml('#0B1318'))
New-StockPlateText '725   /   秋林飞雉 · 玄羽' 73 46 80 'Microsoft YaHei' $ink
New-StockPlateText '后托换装方案     ·     同机位侧视图' 3397 74 50 'Microsoft YaHei' $gold $true
$rule=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#526166'),2)
$canvas.DrawLine($rule,84,189,3392,189)
$names=@('玄羽竞赛后托','战术骨架枪托','镂空轻型枪托','高性能后托','战术伸缩枪托','可调式战术后托')
$caps=@('XUANYU  /  R2','SKELETON  /  R3','CORE','PERFORMANCE','VKT-68S','SPEC-OPS  /  V5')
for($i=0;$i -lt 6;$i++){
    $x=84+1670*($i%2)
    $y=230+864*[Math]::Floor($i/2)
    $number='{0:D2}' -f $i
    $file=Get-ChildItem -LiteralPath $dir -Filter "Profile_${number}_*.png" -File |Select-Object -First 1
    $view=[Drawing.Image]::FromFile($file.FullName)
    $canvas.DrawImage($view,[Drawing.Rectangle]::new([int]$x,[int]$y,1638,741),0,0,$view.Width,$view.Height,[Drawing.GraphicsUnit]::Pixel)
    $view.Dispose()
    New-StockPlateText $number $x ($y+753) 58 'Consolas' $gold
    New-StockPlateText $names[$i] ($x+110) ($y+747) 54 'Microsoft YaHei' $ink
    New-StockPlateText $caps[$i] ($x+1638) ($y+760) 43 'Consolas' $fog $true
}
$canvas.DrawLine($rule,84,2821,3392,2821)
New-StockPlateText 'FPSGAME    /    AP 725    +    MODERN R2' 84 2853 37 'Consolas' $gold
New-StockPlateText 'Blender 静态试装     /     游戏外观设计' 3392 2846 38 'Microsoft YaHei' $fog $true
$sheet.Save((Join-Path $dir 'Six.png'),[Drawing.Imaging.ImageFormat]::Png)
$rule.Dispose()
$canvas.Dispose()
$sheet.Dispose()
Write-Output "Sheet $dir/Six.png"
