"""Contact diagrams in the common skinned frame. Poses are not authored assets."""
import sys,json
from pathlib import Path
from project import project
from common import *
from PIL import Image,ImageDraw,ImageFont
out,w,base=map(Path,sys.argv[1:4])
fit=json.loads((out/'fit.json').read_text())
S=2
bg=(13,20,29);ink='#f1f4f6';sub='#adbdc9';aqua='#77dfd4';yellow='#f5c171';red='#ff876d';slate=(25,34,45)
def canvas(width,height):
    global plate,pen
    plate=Image.new('RGB',(width*S,height*S),bg);pen=ImageDraw.Draw(plate)
def text(x,y,n,label,color=ink,bold=False):
    pen.text((x*S,y*S),label,anchor='lt',fill=color,font=ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',int(n*S)))
def box(l,t,r,b):pen.rounded_rectangle((l*S,t*S,r*S,b*S),S*12,fill=slate)
def done(name):plate.resize((plate.width//S,plate.height//S),Image.Resampling.LANCZOS).save(out/(name+'.png'))
def draw(x,y,width,height,items,scale,center,eye,up):
    plate.paste(project(items,width*S,height*S,scale*S,center,eye,up,1),(x*S,y*S))
def load(what):
    d=np.load(w/(what+'.npz'));return d['p'],d['f']
def side(p):return p*[1,-1,1]
labels_cn=['原厂','电磁加速导轨','魔力紫水晶']
# Section through the same station at the front clamp on all three handguards.
def contour(model):
    v,f=model
    v=v[f];dist=v[:,:,1]+322.13
    ok=(dist.min(1)<0)&(dist.max(1)>0)
    v=v[ok];dist=dist[ok]
    u=np.roll(v,1,axis=1);d=np.roll(dist,1,axis=1)
    i,j=np.where(dist*d<0)
    c=dist[i,j]/(dist[i,j]-d[i,j])
    result=v[i,j]+(u[i,j]-v[i,j])*c[:,None]
    return result[:,[0,2]].reshape(-1,2,2)
def paint_section(x,y,parts):
    W,H=488,245
    im=Image.new('RGB',(W*S,H*S),slate);pd=ImageDraw.Draw(im)
    for c,col,wid in parts:
        segs=(c-[.56,29])*[9.35,-9.35]+[W*.5,H*.5]
        for a,b in segs*S:
            pd.line([tuple(a),tuple(b)],fill=col,width=int(wid*S))
    plate.paste(im,(x*S,y*S))
gr=json.loads((out/'grip_interfaces.json').read_text())
canvas(1756,1100)
text(32,34,40,'A762   /   前握把与护木的接触剖面',bold=True)
text(33,107,19,'浅灰为护木，橙色为当前握把，蓝绿为下移试排。数值是从当前高度向下移动至不相交的距离。',sub)
for x,txt in [(32,'枪身'),(238,'普通垂直握把  ·  当前'),(734,'45° 斜握把  ·  当前'),(1230,'45° 斜握把  ·  下移试排')]:
    text(x,163,21,txt,ink,True)
for i,name in enumerate(labels):
    top=209+i*270
    r=source(base,i,1)
    hull=contour(raw(r/'receiver.bin'))
    box(24,top,216,top+245)
    text(41,top+54,23,labels_cn[i],ink,True)
    for j,key in enumerate(['vertical_foregrip3','canted_foregrip2','canted_foregrip2']):
        delta=gr[name][key]['down_mm']
        item=raw(r/(key+'.bin')) if j!=2 else load(name+'_'+key)
        paint_section(229+500*j,top,[(contour(item),red if j<=1 else aqua,2.6),(hull,'#c3d2e1',2)])
        if j!=2:text(42,top+117+j*40,16,('垂直   ' if j==0 else '斜握   ')+'%.2f mm'%delta,sub)
text(34,1027,18,'三行取斜握把前夹块所在的横截面。斜握把的前后夹块高于中央平面，建议局部修形，避免握持点整体下移。',sub)
done('A762_grips')
