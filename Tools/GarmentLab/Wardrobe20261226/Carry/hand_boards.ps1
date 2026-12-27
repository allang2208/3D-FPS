$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root='F:/FPSGAMEData/ArtReviews/Wardrobe20261226'
$sourceRoot='F:/FPSGAMEData/ArtProduction/Wardrobe20261226'

$font=New-Object System.Drawing.Font('Microsoft YaHei',13,[Drawing.FontStyle]::Bold)
$small=New-Object System.Drawing.Font('Microsoft YaHei',11)
$bg=[Drawing.Color]::FromArgb(18,22,27)
$cream=New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(235,215,176))
$dim=New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(194,202,212))
$out="$root/Carry/Hand27/Boards"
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
        if($cell.crop){
            $source=[Drawing.Rectangle]::new([int]$cell.crop[0],[int]$cell.crop[1],[int]$cell.crop[2],[int]$cell.crop[3])
            $g.DrawImage($image,[Drawing.Rectangle]::new($tx,$ty,$W,$H),$source,[Drawing.GraphicsUnit]::Pixel)
        }else{$g.DrawImage($image,$rect)}
        $g.DrawString($cell.label,$small,$dim,[single]($tx+4),[single]($ty+$H+2))
        $image.Dispose()
    }
    $codec=[Drawing.Imaging.ImageCodecInfo]::GetImageEncoders()|Where-Object {$_.MimeType -eq 'image/jpeg'}|Select-Object -First 1
    $jpeg=[Drawing.Imaging.EncoderParameters]::new(1)
    $jpeg.Param[0]=[Drawing.Imaging.EncoderParameter]::new([Drawing.Imaging.Encoder]::Quality,[long]94)
    $img.Save($File,$codec,$jpeg);$jpeg.Dispose();$g.Dispose();$img.Dispose()
}


$rows=Get-Content -Raw -LiteralPath "$root/Carry/Hand27/index.json"|ConvertFrom-Json -AsHashtable
$highlight=@()
$details=@()
$examples=@('steel_chainmail_Jason_ue_pathfinder_backpack','bandit_marksman_Kaitlin_ue_pathfinder_backpack','workwear_Kaitlin_ue_pathfinder_backpack')
$person=@()
$object=@()
foreach($row in $rows){
    if($row.kind -eq 'web'){
        $ang=if($row.sex -eq 'Jason' -or $row.code -in $examples){1}else{3}
        if($row.code -eq 'knight_plate_Jason_ue_pathfinder_backpack'){$ang=3}
        $level=2
        $suffix='远景 LOD2'
    }else{
        $ang=0;$level=0;$suffix='展示 LOD0'
    }
    $pair=$row.pairs[$ang]
    $first=@{path="$root/Carry/Hand27Before/Studio/$($pair[0]).png";label='修前　 /　'+('{0:N0}' -f $row.original[0])+' 面'}
    $second=@{path="$root/Carry/Hand27After/Studio/$($pair[1][$level]).png";label='修后　 /　'+$suffix+'　 /　'+('{0:N0}' -f $row.levels[$level])+' 面'}
    Write-WardrobeBoard "$out/$($row.code).jpg" "$($row.name)　·　$($row.views[$ang])" @($first,$second) 2 880 704
    if($row.kind -eq 'web'){
        $strip=@($first)
        foreach($num in 0,1,2){
            $strip+=@{path="$root/Carry/Hand27After/Studio/$($pair[1][$num]).png";label="修后　 /　LOD$num　 /　"+('{0:N0}' -f $row.levels[$num])+' 面'}
        }
        Write-WardrobeBoard "$out/$($row.code)_tiers.jpg" "$($row.name)　·　$($row.views[$ang])" $strip 2 770 616
    }
    $left=@{path=$first.path;label=$first.label+'　　'+$row.name}
    $right=@{path=$second.path;label=$second.label}
    if($row.code -in $examples){
        $person+=$left;$person+=$right
        $block=if($row.code.StartsWith('workwear_')){@(344,145,520,256)}else{@(310,528,520,256)}
        $label=if($row.code.StartsWith('workwear_')){'女 · 户外工作套装 · 肩带'}elseif($row.code.StartsWith('steel_chainmail_')){'男 · 灰钢锁子甲 · 腰封'}else{'女 · 荒原盗贼射手 · 腰封'}
        $details+=@{path=$left.path;label="修前　 /　$label";crop=$block}
        $details+=@{path="$root/Carry/Hand27After/Studio/$($pair[1][0]).png";label='修后　 /　近景 LOD0';crop=$block}
        $highlight+=$left
        $highlight+=@{path="$root/Carry/Hand27After/Studio/$($pair[1][0]).png";label='修后　 /　近景 LOD0　 /　'+('{0:N0}' -f $row.levels[0])+' 面'}
    }
    if($row.code -in @('ue_simple_sling_bag','ue_expedition_backpack','ue_leather_pants')){
        $object+=$left;$object+=$right
    }
}
Write-WardrobeBoard "$out/Detail.jpg" '开拓者战术背包　 /　持枪正面　 /　原图同区域放大' $details 2 650 320
Write-WardrobeBoard "$out/Fit.jpg" '背带贴合　 /　近景对近景　 /　同机位、同姿势' $highlight 2 790 632
Write-WardrobeBoard "$out/Worn.jpg" '背带穿戴　 /　相同视角与光照　 /　原始网格与修后远景' $person 2 790 632
Write-WardrobeBoard "$out/Display.jpg" '独立展示件　 /　展示层级下的同机位对照' $object 2 740 592
Write-Output "HAND_BOARDS $($rows.Count)"
