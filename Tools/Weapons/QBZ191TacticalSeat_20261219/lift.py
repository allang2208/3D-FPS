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

from scipy.spatial import cKDTree
v,f=raw(source(base,2,1)/'receiver.bin')
fixed=np.ones(len(v),bool)
samples=[]
for i in range(7):
    orig=np.load(src.parent/'Inputs'/f'plate{i}.npz')
    fixed &= cKDTree(orig['p']).query(v,distance_upper_bound=.002)[0]>.002
    p,t=load('plate'+str(i)) if 'saved' in sys.argv else (orig['p'],orig['f'])
    samples.append((side(p),t))
f=f[fixed[f].all(1)]
a,b=load('rail2')
g,h=load('2_angled_foregrip1');l,m=load('2_light1')
canvas(1610,1380)
text(35,34,43,'散热鳞甲   /   过载抬升空间',bold=True)
text(37,101,19,'同机位追踪抬升。蓝绿色为固定轨道，金色为当前抬升甲片，蓝色为战术手电，棕色为共振二代。',sub)
for row,(age,subtitle) in enumerate([(0.,'静置'),(.46,'后段抬升'),(.805,'中段抬升'),(1.15,'前段抬升')]):
    y=155+row*287
    box(25,y,255,y+275);text(44,y+78,27,subtitle,bold=True)
    text(47,y+142,21,'过载 5 层' if row else '初始状态',yellow if row else sub)
    drawlist=[(side(v),f,[102,123,147]),(side(a),b,[74,215,199]),(side(g),h,[166,124,83]),(side(l),m,[106,177,231])]
    for j,(p,t) in enumerate(samples):
        rise=np.sin(np.pi*np.clip((age-j*.115)/.92,0.,1.))**2
        col=np.array([158,173,191])*(1.-rise)+np.array([249,176,65])*rise
        drawlist.append((p+[0,2.79*rise,6.35*rise],t,col))
    draw(271,y,1316,275,drawlist,3.1,[0,338,39],[1,-.01,-.04],[0,0,1])
text(34,1321,17,'按 UE 材质位移公式在本地重放，非游戏截图。覆盖 1–5 层、腰射及开镜，共 570 组相位采样。',sub)
done('QBZ191_Lift_R1')
