"""Two sheets for the same drawing registration. The embedded plates are the project's own Cycles orthographs."""
from layout import *
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import numpy as np
sys.path.insert(0,str(HERE.parents[1]/'Lockwood300_Ortho_20261227'))
from projection import CAMERAS,raster
import plate as r1
from zipfile import ZipFile,ZIP_DEFLATED
W,H=5400,3450
S=r1.SCALE
data=np.load(GEO/'project.npz')
keys=[s[:-2] for s in data.keys() if s.endswith('_p')]
ink='#132d38';paper='#faf9f4';cool='#1a5c63';muted='#526771';light='#b3c2c0';gold='#996228';gold2='#c99f5c'
views={'top':(3000,601),'front':(396,1610),'side':(3000,1610)}
tints=dict(barrel='#cadadd',receiver='#e4e6e1',details='#ead4a4',frame='#c1d1d6',comb='#ebd6b5',grip='#ecdfc9',forend='#ecdfc9',pad='#b5c3c7',inlay='#cedada',optic='#cad8d8',device='#d0dcdc')
def flat(key):
    # Flat CAD color pass from the same 3D triangle IDs, no masking from the beauty image.
    cam=CAMERAS[key]
    w,h=(4580,346) if key=='top' else (304,1180) if key=='front' else (4580,1180)
    z=np.full((h,w),-1e9,np.float32);ids=np.full((h,w),-1,np.int32)
    ids0=[];base=0
    for k in keys:
        p=data[k+'_p']*[-1,-1,1]
        tri=data[k+'_tri'].astype(np.int32)
        pts=p@cam.T*S+np.array([w/2,h/2+110.5 if key!='top' else h/2,0])
        raster(pts,tri,ids,z,base)
        ids0+=[tuple(bytes.fromhex(tints[k][1:]))+(255,)]*len(tri)
        base+=len(tri)
    ids0.append((0,0,0,0))
    return Image.fromarray(np.array(ids0,np.uint8)[ids])

@lru_cache(None)
def face(k,n):
    name=dict(serif='georgiab.ttf',mono='consola.ttf',code='consolab.ttf',book='msyh.ttc',bold='msyhbd.ttc',header='NotoSerifSC-VF.ttf',sans='bahnschrift.ttf')[k]
    f=ImageFont.truetype('C:/Windows/Fonts/'+name,n)
    if k=='header':f.set_variation_by_axes([720])
    return f

def sheet(drawing):
    p=Image.new('RGB',(W,H),paper)
    d=ImageDraw.Draw(p)
    def txt(x,y,strg,n,ft='book',c=ink,a='lm'):
        d.text((x,y),strg,fill=c,font=face(ft,n),anchor=a)
    def line(x,y,x2,y2,c=light,w=2):
        d.line((x,y,x2,y2),c,w)
    def dash(x,y,x2,y2,c='#b3c2c0'):
        if x==x2:
            for i in range(int(y),int(y2),29):line(x,i,x,min(i+14,y2),c,2)
        else:
            for i in range(int(x),int(x2),29):line(i,y,min(i+14,x2),y,c,2)
    def dot(x,y):
        d.ellipse((x-15,y-15,x+15,y+15),fill=paper,outline=gold,width=3)
        d.ellipse((x-7,y-7,x+7,y+7),fill=gold)
    def cap(x,y,t):
        d.ellipse((x-39,y-39,x+39,y+39),fill=cool)
        txt(x,y-2,t,51,'code',paper,'mm')
    def label(x,y,no,cn,en):
        txt(x,y,no,43,'code',cool)
        line(x+71,y-22,x+71,y+22,light,3)
        txt(x+99,y-1,cn,49,'bold');txt(x+235,y+2,en,37,'mono',muted)
    def call(x,y,bend,stop,level,title,letter=None,right=False):
        d.line([(x,y),(bend,level),(stop,level)],gold,4)
        dot(x,y)
        if right:
            if letter:cap(stop+59,level,letter)
            txt(stop+(119 if letter else 31),level-2,title,46,'bold')
        else:
            if letter:cap(stop-59,level,letter)
            txt(stop-(119 if letter else 31),level-2,title,46,'bold',ink,'rm')
    d.rectangle((0,0,W,20),fill=cool)
    d.rectangle((0,0,999,20),fill=gold2)
    txt(156,90,'FPSGAME   /   WEAPONS     +     AUTUMN PHEASANT',40,'code',cool)
    txt(153,196,'725',147,'serif')
    line(527,154,527,286,gold2,5)
    txt(598,211,'秋林飞雉',98,'header')
    txt(1071,223,'玄羽竞赛型',67,'bold',cool)
    txt(5234,92,'AP–725   /   XUANYU    ·    R1     /     '+('02' if drawing else '01'),44,'code',ink,'rm')
    txt(5236,224,('外观线稿' if drawing else '配色与材质')+'     ·     第三角投影     ·     三视图同尺度',48,'book',muted,'rm')
    line(155,331,5245,331,ink,4)
    txt(157,421,'设计基准',42,'bold')
    txt(156,512,'R6   /   FITTINGS R1',37,'code',cool)
    txt(156,634,'长枪管',44,'bold')
    txt(156,708,'RD–01   +   BL–01',37,'code',muted)
    line(652,370,652,2070)
    label(783,421,'01','俯视','TOP')
    label(158,919,'02','前视','FRONT')
    label(783,919,'03','侧视','SIDE')
    line(154,816,5245,816)
    for xx in (790,3262,4254,5210):
        dash(xx,476,xx,2012,'#c8d2d0')
    for y in (601,1610-S*.06784,1610-S*.04792):
        dash(733 if y==601 else 154,y,5250,y,'#bfccca')
    dash(396,983,396,2032)
    for name,(cx,cy) in views.items():
        if drawing:
            item=flat(name)
        else:
            src=Image.open(GEO/(name+'.png'))
            item=src.resize((round(src.width*S/5800),round(src.height*S/5800)),Image.Resampling.LANCZOS)
        p.paste(item,(int(cx-item.width/2),round(cy-item.height/2-(0 if name=='top' else S*.025))),item)
        if drawing:
            paths=json.loads((GEO/(name+'.json')).read_text(encoding='utf8'))
            for k,j,x,y,x2,y2 in sorted(paths,key=lambda a:-a[1]):
                a,b=cx+S*x,cy+S*y
                u,v=cx+S*x2,cy+S*y2
                if abs(a-u)+abs(b-v)<1.1:continue
                c,w=[(ink,3),('#3a555e',2),('#657d81',1)][j]
                line(a,b,u,v,c,w)
    call(2743,1094,2530,2335,969,'全景红点与可拆导轨')
    call(4715,1419,4482,4238,987,'悬浮胡桃木托腮板')
    call(1767,1498,1524,1423,1837,'战术挂件座')
    call(2720,1418,2491,2336,1827,'护木嵌片','A')
    call(3469,1428,3258,3130,1827,'金雉浮雕','B')
    call(4717,1777,4532,4392,1962,'开放式后托','C')
    line(155,2116,5245,2116,ink,4)
    txt(156,2211,'材质与细节',52,'bold')
    txt(493,2215,'SURFACE STUDIES',38,'mono',muted)
    txt(5240,2214,'蜡面胡桃木    /    石墨灰金属    /    香槟金饰线',41,'book',muted,'rm')
    for i,(id,src,desc,en) in enumerate([('A','III','碳纤维纹与黄铜压边','FOREND'),('B','II','银叶浮雕与鎏金飞雉','RECEIVER'),('C','I','悬浮托腮板与镂空骨架','STOCK')]):
        x=156+i*1710;y=2294
        thumb=Image.open(REV/f'725_X_{src}.png')
        p.paste(thumb.resize((1668,916),Image.Resampling.LANCZOS),(x,y))
        cap(x+42,3269,id)
        txt(x+108,3269,desc,46,'bold')
        txt(x+1663,3271,en,40,'code',muted,'rm')
    line(155,3341,5245,3341)
    txt(156,3390,'游戏外观概念设计    /    仅表示造型比例，非实物尺寸',37,'book',muted)
    txt(5241,3391,'AP–725     +     THIRD ANGLE     /     2026.12',38,'mono',muted,'rm')
    file='725_X_Ortho' if drawing else '725_X_Design'
    p.save(REV/(file+'.png'),compress_level=4)
    p.resize((2160,1380),Image.Resampling.LANCZOS).save(REV/(file+'_Preview.png'))
    print('Printed',file,flush=True)
if __name__=='__main__':
    sheet(False);sheet(True)
    with ZipFile(OUT/'725_X_CAD.zip','w',compression=ZIP_DEFLATED,compresslevel=5) as pack:
        for f in sorted((OUT/'CAD').glob('725_X*')):pack.write(f,'CAD/'+f.name)
        for view in views:pack.write(GEO/(view+'.png'),'Views/'+view+'.png')
        for f in sorted(REV.glob('725_X_*.png')):
            if 'Preview' not in f.name:pack.write(f,'Plates/'+f.name)
        pack.write(HERE/'README.md','README.md')
