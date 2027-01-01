# Pack approved native artwork for the existing Slate outpost card and its three retained atlas brushes.
param([Parameter(Mandatory)][string]$Source)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$out=Join-Path $root 'Content/ColdSteelUI/OutpostUpgrades'
Add-Type -AssemblyName System.Drawing
function Export-OutpostPlate([string]$File,[string]$Dest,[bool]$Atlas) {
    $img=[System.Drawing.Bitmap]::new($File)
    try {
        $names=@("scale","sorting","refining")
        # The fourth slot comes from author_additional_refining.py.
        $count=if($Atlas){$names.Count}else{1}
        for($i=0;$i -lt $count;$i++){
            if($Atlas){
                $leaf='sulfurmine_'+$names[$i]+'.png'
                $w=256; $h=256
                $cw=[int]($img.Width/2);$ch=[int]($img.Height/2)
                $sx=($i%2)*$cw;$sy=[Math]::Floor($i/2)*$ch
                $minx=$cw;$maxx=0;$miny=$ch;$maxy=0
                for($x=0;$x -lt $cw;$x+=2){for($y=0;$y -lt $ch;$y+=2){
                    if($img.GetPixel($x+$sx,$y+$sy).A -gt 18){
                        if($x -lt $minx){$minx=$x};if($x -gt $maxx){$maxx=$x}
                        if($y -lt $miny){$miny=$y};if($y -gt $maxy){$maxy=$y}
                    }
                }}
                if($maxy -le $miny -or $maxx -le $minx){throw "Missing $leaf tile"}
                $left=[Math]::Max(0,$minx-2);$top=[Math]::Max(0,$miny-2)
                $sw=[Math]::Min($cw,$maxx+3)-$left;$sh=[Math]::Min($ch,$maxy+3)-$top
                $sourceRect=[Drawing.Rectangle]::new($sx+$left,$sy+$top,$sw,$sh)
                $scale=228.0/[Math]::Max($sw,$sh)
                $dw=[int]($sw*$scale);$dh=[int]($sh*$scale)
                $box=[Drawing.Rectangle]::new(($w-$dw)/2,($h-$dh)/2,$dw,$dh)
            }else{
                $leaf='SulfurMineCamp.jpg'
                $w=672;$h=322
                $sourceRect=[Drawing.Rectangle]::new(0,0,$img.Width,$img.Height)
                $box=[Drawing.Rectangle]::new(0,0,$w,$h)
            }
            $path=Join-Path $Dest $leaf
            if(Test-Path -LiteralPath $path){throw "Already exists $path"}
            $bmp=[Drawing.Bitmap]::new($w,$h,[Drawing.Imaging.PixelFormat]::Format32bppArgb)
            $g=[Drawing.Graphics]::FromImage($bmp)
            try {
                $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
                $g.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
                if(!$Atlas){$g.Clear([Drawing.Color]::FromArgb(34,39,43))}
                $g.DrawImage($img,$box,$sourceRect,[Drawing.GraphicsUnit]::Pixel)
                if($Atlas){$bmp.Save($path,[Drawing.Imaging.ImageFormat]::Png)}
                else{
                    $codec=[Drawing.Imaging.ImageCodecInfo]::GetImageEncoders()|Where-Object {$_.MimeType -eq 'image/jpeg'}
                    $q=[Drawing.Imaging.EncoderParameters]::new(1)
                    $q.Param[0]=[Drawing.Imaging.EncoderParameter]::new([Drawing.Imaging.Encoder]::Quality,[long]95)
                    $bmp.Save($path,$codec,$q)
                    $q.Dispose()
                }
                Write-Output "Saved $path"
            }finally{$g.Dispose();$bmp.Dispose()}
        }
    }finally{$img.Dispose()}
}
Export-OutpostPlate (Join-Path $Source 'SulfurMineCamp_raw.png') $out $false
Export-OutpostPlate (Join-Path $Source 'SulfurMineTracks_raw.png') $out $true
