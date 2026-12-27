# Original typography master for the apartment objects. Each tile has a four-pixel safe border.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$libraryPath=Split-Path -Parent (Get-Item "$PSScriptRoot/../../Content").Target
$dir="$libraryPath/ArtProduction/Apartment/ApartmentR26_20261227/Swatches"
$sheet=[Drawing.Bitmap]::new(1024,1024)
$g=[Drawing.Graphics]::FromImage($sheet)
$g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.SmoothingMode=[Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.Clear([Drawing.Color]::FromArgb(40,46,48))
function New-PrintInk([string]$hex){return [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($hex))}
function Write-Imprint($text,$size,$x,$y,$b,$bold=$false){
  $style=if($bold){[Drawing.FontStyle]::Bold}else{[Drawing.FontStyle]::Regular}
  $f=[Drawing.Font]::new('Microsoft YaHei UI',[float]$size,$style,[Drawing.GraphicsUnit]::Pixel)
  $g.DrawString($text,$f,$b,[float]$x,[float]$y)
  $f.Dispose()
}
$labels=@(
 'Nº 07|CEDAR|雪松   /   120 mL|BOTANICAL     OIL|#243D3E|#E0D5B7|#CA9263',
 '02|LINEN|洗衣液   /   750 mL|COTTON     CARE|#E4E0CB|#2D4B4E|#567F80',
 '04|RINSE|护理剂   /   500 mL|FABRIC     RINSE|#315B60|#E7E4D1|#C9986F',
 '06|WASH|中性   /   500 mL|DELICATE     WASH|#DAD0B7|#564840|#A5653F',
 'S1|BEANS|焙煎豆   /   250 g|ROAST     No.  8|#262E32|#E3D3B5|#B57540',
 'S2|TEA|乌龙   /   100 g|MIST     OOLONG|#C6C7AC|#2D4542|#547264',
 'S3|SALT|海盐   /   200 g|SEA     CRYSTAL|#E8E0CF|#425157|#826C55',
 'M3|VINEGAR|黑醋   /   300 mL|MELLOW     RICE|#492C22|#E0D1B9|#BB895B',
 'M1|OIL|初榨   /   500 mL|COLD     PRESS|#BEBB94|#303A2C|#72764C',
 'M6|PEPPER|黑椒   /   70 g|BLACK     PEPPER|#2C3538|#E7D5AE|#B37543',
 'A8|EMBER|晚香   /   95 g|SLOW     BURN|#D5CDB7|#332D2A|#93603F',
 'W2|SOAP|净手   /   230 mL|HAND     WASH|#CFD3C5|#384638|#667866',
 '12|MORNING|海湾生活   /   12|HABITAT     NOTES|#354955|#E6DDCB|#D08A65',
 '06|STILL|光与空间   /   06|FIELD     STUDIES|#DDCFB1|#303538|#9A523F',
 'R8|RAIN|伞具   /   8 RIB|WATER     SHIELD|#273239|#D3C3A4|#A77040',
 'P2|HYDRA|补给   /   600 mL|ACTIVE     SERIES|#152731|#CFDACD|#EE9853')
for($i=0;$i -lt $labels.Length;$i++){
 $s=$labels[$i].Split('|')
 $g.ResetTransform()
 $g.TranslateTransform([float](256*($i%4)),[float](256*[math]::Floor($i/4)))
 $bg=New-PrintInk $s[4]
 $fg=New-PrintInk $s[5]
 $spot=New-PrintInk $s[6]
 $pen=[Drawing.Pen]::new($fg,2.4)
 $g.FillRectangle($bg,0,0,256,256)
 $g.FillRectangle($spot,18,16,12,102)
 Write-Imprint $s[0] 28 40 22 $fg $true
 Write-Imprint $s[3] 13 42 65 $fg
 $g.DrawLine($pen,41,96,233,96)
 for($j=0;$j -le 3;$j++){
  $g.DrawArc($pen,[float](173+6*$j),[float](19+5*$j),[float](54-9*$j),[float](54-9*$j),35,244)
 }
 $fs=[Math]::Min(43,[int](300/$s[1].Length))
 Write-Imprint $s[1] $fs 18 116 $fg $true
 Write-Imprint $s[2] 16 21 178 $fg
 for($j=0;$j -lt 17;$j++){$g.FillRectangle($fg,(22+$j*7),217,(2+($j*13)%3),16)}
 $g.FillRectangle($spot,169,220,65,9)
 $pen.Dispose();$bg.Dispose();$fg.Dispose();$spot.Dispose()
}
$g.Dispose();$sheet.Save("$dir/T_A26_Imprints.png",[Drawing.Imaging.ImageFormat]::Png);$sheet.Dispose()
