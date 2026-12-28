$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/AutumnPheasant_20261227/Icons_R2'
$src=Join-Path $work 'Source'
$rev=Join-Path $work 'Review'
[void][IO.Directory]::CreateDirectory($rev)
$names=@('725_EmptyFrame','ue_725_barrel_false','ue_725_barrel_725_short_barrel','ue_725_stock_false','ue_725_stock_725_xuanyu','ue_725_stock_725_stockless')
$labels=@('标准金属框','原厂长枪管','短枪管','原厂枪托','玄羽竞赛后托','无托')
$sheet=[Drawing.Bitmap]::new(1632,1270)
$g=[Drawing.Graphics]::FromImage($sheet)
$g.Clear([Drawing.ColorTranslator]::FromHtml('#0D171D'))
$g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
function Write-BoardText([string]$txt,[int]$x,[int]$y,[int]$px,[string]$type,[string]$color,[bool]$center=$false) {
    $ft=[Drawing.Font]::new($type,$px,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
    $brush=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($color))
    if($center){$x-=.5*$g.MeasureString($txt,$ft).Width}
    $g.DrawString($txt,$ft,$brush,[single]$x,[single]$y)
    $ft.Dispose();$brush.Dispose()
}
Write-BoardText '725　/　枪管与枪托' 61 31 48 'Microsoft YaHei' '#EEE8DE'
Write-BoardText 'AP 725    /    MODIFICATION   02' 1109 50 26 'Consolas' '#D4B583'
$pen=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#506068'),1)
$g.DrawLine($pen,72,123,1560,123)
for($i=0;$i -lt $names.Count;$i++){
    $png=$names[$i]+'.png'
    if($i -gt 0){$png='FramedFirearms/'+$png}
    $img=[Drawing.Image]::FromFile((Join-Path $src $png))
    $x=84+510*($i%3);$y=162+545*[Math]::Floor($i/3)
    $g.DrawImage($img,[Drawing.Rectangle]::new([int]$x,[int]$y,444,444),0,0,$img.Width,$img.Height,[Drawing.GraphicsUnit]::Pixel)
    Write-BoardText $labels[$i] ($x+222) ($y+452) 36 'Microsoft YaHei' '#E2DFD8' $true
    $img.Dispose()
}
$sheet.Save((Join-Path $rev '725_Icons_R2.png'),[Drawing.Imaging.ImageFormat]::Png)
$pen.Dispose();$g.Dispose();$sheet.Dispose()
