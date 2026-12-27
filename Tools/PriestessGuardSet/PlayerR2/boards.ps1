param([string]$Version='R2',[string]$Root='F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/PlayerR2_20261226',[switch]$Quick)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$dest=Join-Path $Root "Compare_$Version"
New-Item -ItemType Directory -Path $dest -Force | Out-Null
$paint=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#e9efee'))
$gold=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#edbf76'))
$green=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#70decc'))
$font=[Drawing.Font]::new('Microsoft YaHei UI',24,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
$title=[Drawing.Font]::new('Microsoft YaHei UI',27,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
function New-PairBoard([string]$Name,[int]$Width,[int]$Height,[string[]]$Labels,[string[]]$Keys,[int[]]$Box=@()) {
    $gap=6
    $head=64
    $b=[Drawing.Bitmap]::new($Width*2+$gap,($Height+$head)*$Keys.Length)
    $g=[Drawing.Graphics]::FromImage($b)
    $g.Clear([Drawing.ColorTranslator]::FromHtml('#11191f'))
    $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    for($i=0;$i -lt $Keys.Length;$i++){
        $y=$i*($Height+$head)
        $g.DrawString($Labels[$i],$title,$paint,20,($y+13))
        $g.DrawString('修前',$font,$gold,($Width-83),($y+15))
        $g.DrawString('修后',$font,$green,($Width+$gap+25),($y+15))
        for($j=0;$j -lt 2;$j++){
            $rev=@('Before',$Version)[$j]
            $key=$Keys[$i]
            if($key.StartsWith('Legs_')){
                $rev=$Version
                $key=@('Original_','Tucked_')[$j]+$key.Substring(5)
            }
            $pic=[Drawing.Image]::FromFile((Join-Path $Root ($rev+'/'+$key+'.png')))
            if($Box.Length -eq 4){$crop=[Drawing.Rectangle]::new($Box[0],$Box[1],$Box[2],$Box[3])}
            else{$crop=[Drawing.Rectangle]::new(0,0,$pic.Width,$pic.Height)}
            $g.DrawImage($pic,[Drawing.Rectangle]::new(($j*($Width+$gap)),($y+$head),$Width,$Height),$crop,[Drawing.GraphicsUnit]::Pixel)
            $pic.Dispose()
        }
    }
    $g.Dispose()
    $b.Save((Join-Path $dest ($Name+'.png')),[Drawing.Imaging.ImageFormat]::Png)
    $b.Dispose()
    Write-Output $Name
}
New-PairBoard '01_Sleeve' 928 464 @('ASH-12   /   左臂袖筒') @('ASH12_View') @(0,544,928,464)
New-PairBoard '02_Metal' 912 608 @('M4A1   /   检视时的右肘和前臂') @('M4Inspect_r_Couter')
New-PairBoard '03_Knees' 912 608 @('Kaitlin   /   双膝上缘') @('Legs_Boot_Unarmed_Idle_0')
New-PairBoard '06_Flex' 912 608 @('Kaitlin   /   深蹲','Kaitlin   /   慢跑') @('Legs_Standard_Crouch_Idle_0','Legs_Standard_Unarmed_Jog_Fwd_0')
New-PairBoard '04_FirstPerson' 800 450 @('ASH-12   /   持枪','AKM   /   持枪','M4A1   /   空仓换弹','Super 90   /   现役手臂') @('ASH12_Eye','AKM_Eye','M4Reload_Eye','Super90MW22_Eye')
New-PairBoard '05_Turn' 576 896 @('Kaitlin   /   正面','Kaitlin   /   侧面') @('Kaitlin_Front','Kaitlin_Side')
if(!$Quick){
    $catalog=Get-Content "$Root/Before/arms_assets.json" -Raw | ConvertFrom-Json -AsHashtable
    $tags=@();$ids=@();$page=0
    foreach($rig in ($catalog.Keys | Sort-Object)){
        if($rig -cmatch '_l$'){$sides=@('l')}elseif($rig -cmatch '_r$'){$sides=@('r')}else{$sides=@('l','r')}
        foreach($side in $sides){
            $labels=@{l='左臂';r='右臂'}
            $tags+=("$rig  /  "+$labels[$side]);$ids+=($rig+'_'+$side)
            if($tags.Length -eq 4){
                $page++
                New-PairBoard ('Arms_{0:d2}' -f $page) 660 440 $tags $ids
                $tags=@();$ids=@()
            }
        }
    }
    if($ids.Length -ne 0 -or $page -ne 11){throw 'Expected 44 arm views.'}
}
$paint.Dispose();$gold.Dispose();$green.Dispose();$font.Dispose();$title.Dispose()
