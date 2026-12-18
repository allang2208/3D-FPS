"""Same-view game inventory plates for the two 201 meshes. Layout and crops only."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
t=Path(__file__).resolve().parents[1]
root=t.parents[1]
r=Path('F:/FPSGAMEData/ArtReviews')/t.name
before=r/'Surface201R2_20261217'
after=r/'Arc201_20261217'
fontdir=root/'Content/UI/GunsmithWorkbench/Fonts'
def font(px,weight='Medium'):
    return ImageFont.truetype(str(fontdir/f'NotoSansSC-{weight}.otf'),px)
def board(name,headline,cases,width,height):
    gutter=16
    paper=Image.new('RGB',(width*2+80,(height+76)*len(cases)+116),'#11161d')
    draw=ImageDraw.Draw(paper);white='#f3f5f9';gold='#ffb85d';dim='#bdc6d0'
    draw.rectangle([32,27,38,65],fill=gold)
    draw.text((56,46),'201 轻机枪   /   '+headline,fill=white,font=font(34,'Bold'),anchor='lm')
    draw.text((paper.width-32,46),'游戏内检视    ·    同机位对比',fill=dim,font=font(21),anchor='rm')
    draw.line([32,88,paper.width-32,88],fill='#424c57',width=1)
    for i,(caption,path,clip) in enumerate(cases):
        for j,folder in enumerate([before,after]):
            x=32+j*(width+gutter); y=102+i*(height+76)
            photo=Image.open(folder/'Streamed'/path).convert('RGB')
            if clip:photo=photo.crop(clip)
            assert abs((photo.width/photo.height)-(width/height))<.001
            draw.rectangle((x,y,x+width-1,y+58),fill='#222b35')
            draw.text((x+16,y+29),['调整前','调整后'][j],fill=dim if j==0 else gold,font=font(24,'Bold'),anchor='lm')
            draw.text((x+width-16,y+29),caption,fill=white,font=font(22),anchor='rm')
            if photo.size!=(width,height):photo=photo.resize((width,height),Image.Resampling.LANCZOS)
            paper.paste(photo,(x,y+58))
    paper.save(after/(name+'.png'),compress_level=3)
board('201_detail','上缘与主弧线',[
 ('标准版   ·   满仓','201_std_40_side.png',(521,113,1417,653)),
 ('加长版   ·   空仓','201_long_00_side.png',(513,102,1409,642))],896,540)
board('201_empty','空仓',[
 ('标准版','201_std_00_side.png',None),
 ('加长版','201_long_00_side.png',None)],784,784)
board('201_full','满仓斜侧面',[
 ('标准版   ·   40 / 40','201_std_40_angle.png',None),
 ('加长版   ·   50 / 50','201_long_50_angle.png',None)],784,784)
board('201_curve','整体弧线',[
 ('标准版   ·   满仓','201_std_40_side.png',None),
 ('加长版   ·   空仓','201_long_00_side.png',None)],734,734)
print('Wrote 4 comparison plates')
