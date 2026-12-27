param([string]$Version='Contact27', [switch]$Preview)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root='F:/FPSGAMEData/ArtReviews/Wardrobe20261226'
$sourceRoot='F:/FPSGAMEData/ArtProduction/Wardrobe20261226'
$catalog=Get-Content -Raw "$sourceRoot/Before/inventory.json"|ConvertFrom-Json -AsHashtable
$font=New-Object System.Drawing.Font('Microsoft YaHei',13,[Drawing.FontStyle]::Bold)
$small=New-Object System.Drawing.Font('Microsoft YaHei',11)
$bg=[Drawing.Color]::FromArgb(18,22,27)
$cream=New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(235,215,176))
$dim=New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(194,202,212))
$out="$root/Carry/Contact27/Compare"
New-Item -ItemType Directory -Path $out -Force |Out-Null
function Write-WardrobeBoard([string]$File,[string]$Title,[array]$Tiles,[int]$Columns,[int]$W,[int]$H){
    $rows=[math]::Ceiling($Tiles.Count/$Columns)
    $img=New-Object Drawing.Bitmap(($Columns*($W+8)+8),($rows*($H+38)+52))
    $g=[Drawing.Graphics]::FromImage($img)
    $g.Clear($bg)
    $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.DrawString($Title,$font,$cream,11,9)
    for($j=0;$j -lt $Tiles.Count;$j++){
        $cell=$Tiles[$j];$filePath=$cell.path
        if(!(Test-Path -LiteralPath $filePath)){throw "Capture pending $filePath"}
        $tx=8+($j%$Columns)*($W+8);$ty=44+[math]::Floor($j/$Columns)*($H+38)
        $image=[Drawing.Image]::FromFile($filePath)
        $scale=[math]::Min($W/$image.Width,$H/$image.Height)
        $xSize=[int]($image.Width*$scale);$ySize=[int]($image.Height*$scale)
        $rect=[Drawing.Rectangle]::new([int]($tx+($W-$xSize)*.5),[int]($ty+($H-$ySize)*.5),$xSize,$ySize)
        $g.DrawImage($image,$rect)
        $g.DrawString($cell.label,$small,$dim,[single]($tx+4),[single]($ty+$H+2))
        $image.Dispose()
    }
    $codec=[Drawing.Imaging.ImageCodecInfo]::GetImageEncoders()|Where-Object {$_.MimeType -eq 'image/jpeg'}|Select-Object -First 1
    $jpeg=[Drawing.Imaging.EncoderParameters]::new(1)
    $jpeg.Param[0]=[Drawing.Imaging.EncoderParameter]::new([Drawing.Imaging.Encoder]::Quality,[long]94)
    $img.Save($File,$codec,$jpeg);$jpeg.Dispose();$g.Dispose();$img.Dispose()
}


$base="$root/Carry"
$hero=@(
  @('blue_mage_Kaitlin_ue_melee_combat_belt_A','蓝色法师　/　女　/　髋侧袍裙与破阵近战腰带'),
  @('blue_mage_Kaitlin_ue_melee_combat_belt_B','蓝色法师　/　女　/　袍裙背面'),
  @('blue_mage_Kaitlin_ue_melee_combat_belt_C','蓝色法师　/　女　/　下蹲'),
  @('modern_tactical_Kaitlin_ue_pathfinder_backpack_C','现代战术　/　女　/　开拓者战术背包 · 下蹲'),
  @('modern_tactical_Jason_ue_expedition_backpack_B','现代战术　/　男　/　重装远征背包 · 胸带'),
  @('modern_tactical_Kaitlin_ue_expedition_backpack_B','现代战术　/　女　/　重装远征背包 · 胸带'),
  @('knight_plate_Kaitlin_ue_tactical_magazine_belt_C','骑士重甲　/　女　/　战术弹匣腰带 · 下蹲'),
  @('knight_plate_Jason_ue_melee_combat_belt_C','骑士重甲　/　男　/　破阵近战腰带 · 下蹲'),
  @('knight_plate_Kaitlin_ue_arcane_conduit_belt_A','骑士重甲　/　女　/　星律导能腰带'),
  @('priestess_guard_Jason_ue_pathfinder_backpack_C','密陵守卫重铠　/　男　/　开拓者战术背包 · 下蹲'),
  @('priestess_guard_Kaitlin_ue_special_duty_backpack_B','密陵守卫重铠　/　女　/　特勤重载远征背包'),
  @('priestess_guard_Kaitlin_ue_leather_quiver_belt_A','密陵守卫重铠　/　女　/　皮革箭袋腰带'),
  @('heavy_tactical_Kaitlin_ue_pathfinder_backpack_B','暗影重装战术　/　女　/　开拓者战术背包 · 弹匣包与肩带扣'),
  @('heavy_tactical_Kaitlin_ue_portable_backpack_C','暗影重装战术　/　女　/　行军背包 · 下蹲'),
  @('heavy_tactical_Jason_ue_farreach_backpack_A','暗影重装战术　/　男　/　远界智能远征背包'),
  @('archmage_Kaitlin_ue_expedition_backpack_B','星曜大法师　/　女　/　重装远征背包')
)
foreach($q in $hero){
    $file=$q[0]+'.png'
    $before="$base/After/Studio/$file"
    $after="$base/$Version/Studio/$file"
    if(!(Test-Path $after)){continue}
    $pair=@(@{path=$before;label='修前   ·   Carry After'},@{path=$after;label='修后   ·   '+$Version})
    $name=$q[0]+'.jpg'
    if($Preview){$name=$Version+'_'+$name}
    Write-WardrobeBoard "$out/$name" $q[1] $pair 2 870 696
}
if(!$Preview){
    $label='heavy_tactical_Kaitlin_ue_pathfinder_backpack_B'
    if((Test-Path "$base/Contact27/Round1/Studio/$label.png") -and (Test-Path "$base/Carrier27/Studio/$label.png")){
        $pair=@(@{path="$base/Contact27/Round1/Studio/$label.png";label='首版　 ·　 腰封和扣具旁可见灰色边角'},@{path="$base/Carrier27/Studio/$label.png";label='终版　 ·　 局部修整后'})
        Write-WardrobeBoard "$out/Carrier.jpg" '暗影重装战术　/　女　/　开拓者战术背包 · 本轮两版对比' $pair 2 880 704
    }
    $angles=@(
        @('knight_plate_Kaitlin_CrouchIdle_2','骑士重甲　 /　女　 /　下蹲时的侧甲与腰带'),
        @('priestess_guard_Jason_CrouchIdle_0','密陵守卫重铠　 /　男　 /　下蹲时的腰封与皮条'),
        @('modern_tactical_Kaitlin_CrouchIdle_1','现代战术　 /　女　 /　下蹲时的肩带与防弹衣')
    )
    $original=Get-Content "$base/Contact27/Diagnosis/cameras.json" -Raw |ConvertFrom-Json -AsHashtable
    $result=Get-Content "$base/Contact27/Profiles/cameras.json" -Raw |ConvertFrom-Json -AsHashtable
    $tiles=@()
    foreach($a in $angles){
        $id=$a[0]
        if(($original[$id]|ConvertTo-Json -Compress) -ne ($result[$id]|ConvertTo-Json -Compress)){throw "Different cameras $id"}
        $left=@{path="$base/Contact27/Diagnosis/$id.png";label='修前　·　'+$a[1]}
        $right=@{path="$base/Contact27/Profiles/$id.png";label='修后　·　'+$a[1]}
        Write-WardrobeBoard "$out/$id.jpg" $a[1] @($left,$right) 2 880 704
        $tiles+=$left
        $tiles+=$right
    }
    Write-WardrobeBoard "$out/Close.jpg" '下蹲贴合   /   固定机位　　左为修前　·　右为修后' $tiles 2 740 592
}
