param([string]$Version='Before',[string]$Mode='full')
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
$out="$root/$Version/Boards"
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
    $img.Save($File,[Drawing.Imaging.ImageFormat]::Jpeg);$g.Dispose();$img.Dispose()
}
if($Mode -eq 'guard'){
    $cells=@()
    $q=$catalog.sets|Where-Object {$_.id -eq 'priestess_guard'}
    $keys=@('set_priestess_guard')+$q.pieces
    $tags=@('整套图纸','翎盔','胸铠','腿甲','护手','战靴')
    for($i=0;$i -lt 6;$i++){
        $cells+=@{path="F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261226-PriestessGuard/Spreads/T_Workshop_$($keys[$i]).png";label=$tags[$i]}
    }
    Write-WardrobeBoard "$root/Folio/Guard.jpg" '密陵守卫重铠    /    卷四    ·    重甲' $cells 2 655 491
    return
}
if($Mode -eq 'folio'){
    $cells=@(@{path="$root/Folio/06_desert_eagle.jpg";label="06   /   .50 Desert Eagle"})
    Write-WardrobeBoard "$out/Folio.jpg" '装备图册    /    卷二    ·    手枪' $cells 1 896 672
    return
}
$poses=@{Front='正面';Side='侧面';Back='背面';Collar='领口';Knee='膝甲与靴口';Crouch='蹲姿';Raised='举臂';Guard='格挡受击';Dead='倒地末帧';Far='远景网格'}
if($Mode -eq 'seams'){
    $pages=@(
        @('steel_chainmail_FP_M4Reload_l_Shoulder','灰钢锁子甲   ·   换弹时的左臂内衬'),
        @('st6_tactical_Jason_Collar','ST6 战术上衣   ·   男款肩颈'),
        @('blue_mage_Jason_Crouch','蓝色法师袍   ·   男款下蹲'),
        @('blue_mage_Kaitlin_Collar','蓝色法师袍   ·   女款领口')
    )
    $cells=@()
    foreach($page in $pages){foreach($v in 'Before',$Version){
        $lab=if($v -eq 'Before'){'修前'}else{'修后'}
        $cells+=@{path="$root/$v/Studio/$($page[0]).png";label="$lab    /    $($page[1])"}
    }}
    Write-WardrobeBoard "$out/Seams.jpg" '穿戴复查    /    同机位对照' $cells 2 554 369
    $cells=@()
    foreach($v in 'Before',$Version){foreach($pose in 'Front','Side','Back'){
        $lab=if($v -eq 'Before'){'修前'}else{'修后'}
        $cells+=@{path="$root/$v/Studio/blue_mage_Kaitlin_$pose.png";label="$lab    /    $($poses[$pose])"}
    }}
    Write-WardrobeBoard "$out/BlueRobe.jpg" '蓝色法师袍    /    女款裙摆与内搭' $cells 3 336 523
    return
}
if($Mode -eq 'key'){
    $list=@('st6_tactical_Jason_Collar','st6_tactical_Kaitlin_Collar')
    if($Version -ne 'ReviewR1'){$list+=@('ranger_field_Kaitlin_Collar','workwear_Kaitlin_Collar')}
    $cells=@()
    foreach($name in $list){
        $desc=if($name.StartsWith('st6')){if ($name.Contains('Jason')){'ST6 男款'}else{'ST6 女款'}}elseif ($name.StartsWith('ranger')){'野行射手 女款'}else{'户外工作 女款'}
        foreach($v in 'Before',$Version){
            $lab=if($v -eq 'Before'){'修前'}else{'修后'}
            $cells+=@{path="$root/$v/Studio/$name.png";label="$desc    /    $lab"}
        }
    }
    Write-WardrobeBoard "$out/Necks.jpg" '领口与肩部    /    同机位对照' $cells 2 569 379
    return
}
foreach($set in $catalog.sets){
    $key=$set.id
    if($Mode -eq 'full'){
        foreach($job in 'Wear','Detail','Motion','Arms'){
            $cells=@()
            $cols=3;$w=356;$h=554
            if ($job -eq 'Arms'){
                $cols=3;$w=448;$h=300
                foreach($pose in @('M4Reload_Eye','M4Reload_l','M4Reload_r','ASH12_Eye','ASH12_l','ASH12_r','RuneSword_Eye','RuneSword_l','RuneSword_r')){
                    $cells+=@{path="$root/$Version/Studio/${key}_FP_$pose.png";label=$pose}
                }
            }else{
                if($job -eq 'Wear'){$names=@('Front','Side','Back')}
                if($job -eq 'Detail'){$names=@('Collar','Knee','Far');$w=430;$h=290}
                if($job -eq 'Motion'){$names=@('Crouch','Raised','Guard','Dead');$cols=4;$w=360;$h=240}
                foreach($sex in 'Jason','Kaitlin'){
                    foreach($pose in $names){
                        $cells+=@{path="$root/$Version/Studio/${key}_${sex}_$pose.png";label="$sex    $($poses[$pose])"}
                    }
                }
            }
            if(@($cells|Where-Object {!(Test-Path -LiteralPath $_.path)}).Count){continue}
            Write-WardrobeBoard "$out/${key}_$job.jpg" "$($set.name)   /   $Version   ·   $job" $cells $cols $w $h
        }
    }elseif($Mode -eq 'compare'){
        foreach($job in 'Body','Arms'){
            $cells=@()
            $names=if($job -eq 'Arms'){@('FP_M4Reload_l_Shoulder','FP_M4Reload_r_Fold','FP_ASH12_Eye')}else{@('Jason_Front','Kaitlin_Front','Kaitlin_Back')}
            foreach($v in 'Before',$Version){
                $lab=if($v -eq 'Before'){'修前'}else{'修后'}
                foreach($pose in $names){$cells+=@{path="$root/$v/Studio/${key}_$pose.png";label="$lab     $pose"}}
            }
            if(@($cells|Where-Object {!(Test-Path -LiteralPath $_.path)}).Count){continue}
            if($job -eq 'Arms'){Write-WardrobeBoard "$out/${key}_Compare$job.jpg" "$($set.name)   /   第一人称同机位" $cells 3 450 300}
            else{Write-WardrobeBoard "$out/${key}_Compare$job.jpg" "$($set.name)   /   同机位" $cells 3 315 490}
        }
    }
}
$font.Dispose();$small.Dispose();$dim.Dispose();$cream.Dispose()
