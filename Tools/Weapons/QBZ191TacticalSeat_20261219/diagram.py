"""Orthographic projections of the fitted game meshes. No Unreal viewport or actor capture."""
from pathlib import Path
import numpy as np,sys
from PIL import Image,ImageFont,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'QBZ191TacticalReview_20261219'))
from project import project
from common import *
src,w,out=map(Path,sys.argv[1:4])
base=src.parents[2]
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

if 'saved' in sys.argv[4:]:w=w/'SavedLOD0'
names=['原厂','碳纤维螺旋过热','散热鳞甲']
def body(i):
    p,t=raw(source(base,i,1)/'receiver.bin')
    if i:
        a,b=load('rail'+str(i));t=np.vstack([t,b+len(p)]);p=np.vstack([p,a])
    return p,t
canvas(1614,1314)
text(36,34,42,'QBZ-191　/　轨面贴合',bold=True)
text(36,104,18,'所有夹座朝下排列，保留真实齿槽。灰色为枪身与导轨，彩色为战术件。',sub)
for j,(key,col) in enumerate(zip(['红色镭射','赐福镭射','战术手电'],[red,yellow,aqua])):text(318+j*432,159,24,key,col,True)
for index,(i,s) in enumerate([(0,1),(0,2),(1,1),(1,2),(2,1)]):
    a,b=body(i);y0=208+index*205
    box(23,y0,279,y0+192)
    text(40,y0+50,24,names[i],bold=True)
    text(40,y0+105,20,'前段单挂' if i==2 else ('主槽' if s==1 else '副槽'),sub)
    axis=np.array([0,0,-1]) if i==2 else np.array([1 if s==1 else -1,0,0])
    front=np.array([0,1,0])
    for j,k in enumerate(types):
        p,t=load(f'{i}_{k}{s}')
        d=p@axis;seat=p[d<d.min()+.64]
        ctr=(seat.max(0)+seat.min(0))*.5+axis*2.5
        x=292+j*432
        draw(x,y0,420,192,[(side(a),b,[142,157,175]),(side(p),t,[[237,134,90],[236,184,88],[52,192,180]][j])],5.5,side(ctr),np.cross(front,axis)+.018*axis-.028*front,axis)
text(32,1253,18,'正交网格投影　 /　同倍率局部视图　 /　图中颜色仅区分部件，未展示游戏着色。',sub)
done('QBZ191_Contact_R1')
canvas(1600,1360)
text(37,34,44,'QBZ-191　/　导轨与前握把',bold=True)
text(37,105,19,'蓝绿为导轨，棕色为共振二代前握把。右列展示同一枪身装配后的轮廓。',sub)
for i in range(3):
    v,f=raw(source(base,i,1)/'receiver.bin');v=side(v)
    def shade(p):
        a=np.tile([145,161,178],(len(p),1));s=(p[:,1]>309)&(p[:,1]<370)&(np.abs(p[:,0]-.84)>17.9)&(p[:,2]>51.7)&(p[:,2]<74.7)
        a[s]=[66,212,192]
        return a
    y0=162+386*i
    box(24,y0,278,y0+363)
    text(44,y0+64,24,names[i],bold=True)
    text(44,y0+127,35,'底部单挂' if i==2 else '双侧挂点',aqua,True)
    text(44,y0+217,18,['沿用两侧六齿短轨','新增双侧固定短轨','固定长底轨'][i],sub)
    text(44,y0+257,17,['红镭射与手电','赐福镭射与手电','前段安装赐福镭射'][i],yellow)
    items=[(v,f,shade if i==0 else [145,161,178])]
    if i:
        g,h=load('rail'+str(i));items.append((side(g),h,[66,212,192]))
    v,t=load(f'{i}_angled_foregrip1');items.append((side(v),t,[160,122,87]))
    mid=[0,[294,309,342][i],[38,35,24][i]]
    draw(291,y0,633,363,items,[1.9,1.79,1.52][i],mid,[1,-.16,-.26],[0,0,1])
    v,f=load(f'{i}_'+('red1' if i==0 else 'gold1'));items.append((side(v),f,[245,143,85] if not i else [239,184,94]))
    if i!=2:
        v,t=load(f'{i}_light2');items.append((side(v),t,[116,178,232]))
        draw(937,y0,636,363,items,1.99,[0,324,63],[.06,-.18,1],[-1,0,0])
    else:draw(937,y0,636,363,items,1.62,[0,355,22],[1,-.14,.038],[0,0,1])
text(39,1311,17,'左右为分组着色的模型投影。双挂右图为俯视，前罩底挂右图为侧视。',sub)
done('QBZ191_Mounts_R1')
