param([string]$Version='Compare')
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
$out="$root/Carry/Compare"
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

$hero=@(
    @('bandit_marksman_Kaitlin_1','女 · 荒原盗贼射手    /    皮革箭袋腰带与开拓者战术背包 · 蹲姿'),
    @('ranger_field_Jason_0','男 · 野行射手    /    皮革箭袋腰带与特勤重载远征背包'),
    @('blue_mage_Kaitlin_ue_melee_combat_belt_A','女 · 蓝色法师    /    腰带下方袍裙暗斑 · 修前已存在'),
    @('steel_chainmail_Kaitlin_0','女 · 灰钢锁子甲    /    开拓者战术背包与破阵腰带'),
    @('priestess_guard_Kaitlin_ue_simple_sling_bag_A','女 · 密陵守卫重铠    /    简易斜挎包'),
    @('steel_chainmail_Jason_ue_expedition_backpack_B','男 · 灰钢锁子甲    /    重装远征背包'),
    @('steel_chainmail_Kaitlin_ue_expedition_backpack_B','女 · 灰钢锁子甲    /    重装远征背包'),
    @('priestess_guard_Jason_ue_special_duty_backpack_B','男 · 密陵守卫重铠    /    特勤重载远征背包'),
    @('priestess_guard_Kaitlin_ue_pathfinder_backpack_B','女 · 密陵守卫重铠    /    开拓者战术背包'),
    @('heavy_tactical_Jason_ue_melee_combat_belt_A','男 · 暗影重装战术    /    破阵近战腰带'),
    @('heavy_tactical_Kaitlin_ue_tactical_magazine_belt_A','女 · 暗影重装战术    /    战术弹匣腰带'),
    @('priestess_guard_Kaitlin_ue_arcane_conduit_belt_A','女 · 密陵守卫重铠    /    星律导能腰带'),
    @('archmage_Jason_ue_portable_backpack_C','男 · 星曜大法师    /    行军背包 · 蹲姿'),
    @('knight_plate_Kaitlin_ue_simple_sling_bag_A','女 · 骑士重甲    /    简易斜挎包'),
    @('ranger_field_Jason_ue_leather_quiver_belt_B','男 · 野行射手    /    皮革箭袋腰带'),
    @('heavy_tactical_Kaitlin_0','女 · 暗影重装战术    /    腰带与背包同时穿戴'),
    @('priestess_guard_Kaitlin_0','女 · 密陵守卫重铠    /    腰带与背包同时穿戴'),
    @('priestess_guard_Jason_1','男 · 密陵守卫重铠    /    腰带与背包同时穿戴 · 蹲姿'),
    @('observatory_scholar_Kaitlin_2','女 · 观星秘学者    /    远景模型'),
    @('knight_plate_Jason_ue_melee_combat_belt_B','男 · 骑士重甲    /    破阵近战腰带 · 后腰'),
    @('st6_tactical_Kaitlin_ue_farreach_backpack_C','女 · ST6    /    远界智能远征背包 · 蹲姿')
)
foreach($p in $hero){
    $area=if($p[0] -match '_\d$'){'Combined'}else{'Studio'}
    $a="$root/Carry/Before/$area/$($p[0]).png"
    $z="$root/Carry/After/$area/$($p[0]).png"
    if((Test-Path $a) -and (Test-Path $z)){
        $cells=@(@{path=$a;label='修前'},@{path=$z;label='修后'})
        Write-WardrobeBoard "$out/$($p[0]).jpg" $p[1] $cells 2 840 672
    }
}
$library=Get-Content -Raw "$sourceRoot/Carry/Before/items.json"|ConvertFrom-Json -AsHashtable
$items=Get-Content -Raw "$sourceRoot/Carry/Before/inventory.json"|ConvertFrom-Json -AsHashtable
foreach($g in $catalog.sets){
    foreach($sex in 'Jason','Kaitlin'){
        $n=if($sex -eq 'Jason'){'男'}else{'女'}
        $cells=@()
        foreach($item in $items.belts+$items.bags){
            foreach($v in 'A','B','C'){
                $code="$($g.id)_${sex}_${item}_$v"
                $i=0
                foreach($when in 'Before','After'){
                    $title=if($i -eq 0){'修前'}else{'修后'}
                    $cells+=@{path="$root/Carry/$when/Studio/$code.png";label="$($library[$item].name) · $v · $title"}
                    $i++
                }
            }
        }
        if(@($cells | Where-Object {!(Test-Path $_.path)}).Count -eq 0){
            $file="$out/$($g.id)_$sex.jpg"
            if($cells.Count -eq 66){Write-WardrobeBoard $file "$($g.name)　/　$n　/　每两列为同一机位的修前和修后" $cells 6 350 280}
        }
    }
}
