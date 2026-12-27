param([string]$Pass='Motion',[string]$Set='Body',[string]$Root='F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/PlayerR1_20261226')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
function New-ArmorBoard([string]$Name,[int]$Cols,[int]$W,[int]$H,[string[]]$Labels,[string[]]$Images) {
    $dest=Join-Path $Root $Pass
    $b=[Drawing.Bitmap]::new([int]($Cols*($W+4)-4),[int](($Images.Count/$Cols)*($H+56)))
    $canvas=[Drawing.Graphics]::FromImage($b)
    $canvas.Clear([Drawing.ColorTranslator]::FromHtml('#151c23'))
    $canvas.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $canvas.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $canvas.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $font=[Drawing.Font]::new('Microsoft YaHei UI',22,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
    $color=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#eaedf0'))
    $style=[Drawing.StringFormat]::new()
    $style.Alignment=[Drawing.StringAlignment]::Center
    $style.LineAlignment=[Drawing.StringAlignment]::Center
    for ($i=0;$i -lt $Images.Count;$i++){
        $f=Join-Path $dest ($Images[$i]+'.png')
        $pic=[Drawing.Image]::FromFile($f)
        $x=[int](($i%$Cols)*($W+4))
        $y=[int]([Math]::Floor($i/$Cols)*($H+56))
        $canvas.DrawImage($pic,[Drawing.Rectangle]::new($x,$y,$W,$H))
        $pic.Dispose()
        $canvas.DrawString($Labels[$i],$font,$color,[Drawing.RectangleF]::new($x,($y+$H),$W,56),$style)
    }
    $canvas.Dispose()
    $b.Save((Join-Path $dest ($Name+'.png')),[Drawing.Imaging.ImageFormat]::Png)
    $b.Dispose();$style.Dispose();$color.Dispose();$font.Dispose()
}
if($Set -eq 'Body'){
    foreach($body in @('Jason','Kaitlin')){
        New-ArmorBoard $body 3 612 952 @("$body    /    正面","$body    /    侧面","$body    /    背面") @("${body}_Front","${body}_Side","${body}_Back")
    }
}
if($Set -eq 'Arms'){
    foreach($rig in @('AKM','M4_reload','RuneSword','Super90')){
        New-ArmorBoard ($rig+'_sheet') 2 666 444 @('左手 · 掌背侧','右手 · 掌背侧','左手 · 掌心侧','右手 · 掌心侧') @("${rig}_l_upper","${rig}_r_upper","${rig}_l_inner","${rig}_r_inner")
    }
    New-ArmorBoard 'Arms' 2 750 500 @('AKM    /    持枪','M4A1    /    空仓换弹','符文剑    /    持剑','Super 90    /    持枪') @('AKM_View','M4_reload_View','RuneSword_View','Super90_View')
}
if($Set -eq 'Evidence'){
    New-ArmorBoard 'Coverage' 2 738 492 @('AKM · 原材质','AKM · 绿色为皮革','M4A1 · 原材质','M4A1 · 绿色为皮革') @('AKM_View','AKM_ID','M4_reload_View','M4_reload_ID')
    New-ArmorBoard 'KneeFit' 2 738 492 @('Jason · 膝甲','Kaitlin · 膝甲') @('Jason_Knees','Kaitlin_Knees')
    New-ArmorBoard 'Elbows' 3 510 340 @('AKM','M4A1','符文剑','ASH-12','Super 90','M4A1 · 检视') @('AKM_Cut','M4_reload_Cut','RuneSword_Cut','ASH12_Cut','Super90_Cut','M4_inspect_Cut')
    New-ArmorBoard 'ViewProof' 3 510 340 @('AKM','M4A1','符文剑','ASH-12','Super 90','M4A1 · 检视') @('AKM_ID','M4_reload_ID','RuneSword_ID','ASH12_ID','Super90_ID','M4_inspect_ID')
    New-ArmorBoard 'Close' 2 738 492 @('AKM · 护臂','M4A1 · 检视','符文剑 · 握柄','Super 90 · 手腕') @('AKM_l_upper','M4_inspect_Outer','RuneSword_Both','Super90_l_inner')
}
if($Set -eq 'Camera'){
    $r=@('AKM','M4_reload','ASH12','Super90','RuneSword','M4_inspect')
    $titles=@('AKM · 持枪','M4A1 · 空仓换弹','ASH-12 · 持枪','Super 90 · 持枪','符文剑 · 握持','M4A1 · 检视')
    New-ArmorBoard 'FirstPerson' 2 800 450 $titles @($r | ForEach-Object { $_+'_Eye' })
    New-ArmorBoard 'Sections' 2 800 450 $titles @($r | ForEach-Object { $_+'_EyeID' })
    New-ArmorBoard 'Gauntlets' 2 720 480 @('AKM · 左手腕','M4A1 · 换弹','符文剑 · 右手腕','Super 90 · 左手腕') @('AKM_l_upper','M4_reload_l_inner','RuneSword_r_upper','Super90_l_inner')
    New-ArmorBoard 'Details' 2 720 480 @('ASH-12 · 左臂近景','ASH-12 · 浅蓝为内衬','M4A1 · 右肘外侧','Kaitlin · 膝甲上缘') @('ASH12_View','ASH12_ID','M4_inspect_Outer','../Detail/Kaitlin_Knees')
}
