from common import *
from hands import *
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
sys.path.append(str(Path(__file__).resolve().parent.parent/'QBZ191TacticalReview_20261219'))
from project import project
S=2
ink='#f0f4f7';muted='#afbfca';cool='#7fe5d9';warm='#ffcd87';alert='#ff9977'
steel=[141,158,175];jaw=[54,192,181];hand=[187,117,71];brown=[158,114,78];blue=[100,175,238];gold=[243,187,92];red=[232,124,76]
def start(W,H):
    global img,pen
    img=Image.new('RGB',(W*S,H*S),(13,20,29));pen=ImageDraw.Draw(img)
def save(file):
    img.resize((img.width//S,img.height//S),Image.Resampling.LANCZOS).save(out/(file+'.png'))
@lru_cache(None)
def font(n,b):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',int(n*S))
def txt(x,y,n,label,col=ink,bold=True):
    pen.text((x*S,y*S),label,anchor='lt',font=font(n,bold),fill=col)
def box(x,y,r,b):pen.rounded_rectangle((x*S,y*S,r*S,b*S),radius=S*9,fill=(25,34,45))
def panel(x,y,width,height,scene,size,ctr,dir,up=(0,0,1)):
    im=project(scene,width*S,height*S,S*size,ctr,dir,up,1)
    img.paste(im,(x*S,y*S))

from scipy.spatial import cKDTree
review=out/'RailRevision';trial=w/'RailRevision'
def done(file):img.resize((img.width//S,img.height//S),Image.Resampling.LANCZOS).save(review/(file+'.png'))
def mesh(key,k):
    return np.load(trial/(key+'_'+k+'.npz'))
def use_body(i,prior=False,angle=1):
    if prior:
        v,t=fetch(f'cover_{i}_'+('laser' if i==1 else ''))
    else:v,t=fetch(f'assembly_{i}___angled')
    return [(v,t,[135,153,171]),(*geo(i,'angled_foregrip1'),[115,102,89])]
def old(i,s=1):
    v,t=fetch(str(i)+'_laser_side'+str(s))
    if i==1 and s==2:v=v+[0,0,4.]
    return v,t,[240,133,86]
def rail(key):
    d=mesh(key,'rail');v=d['p']
    d0={'EX_L':27.962,'EX_R':27.262,'RL_L':27.45,'RL_Nose':28.94}[key]
    def style(P):
        dist=abs(P[:,0])-d0
        col=np.tile([46,171,156],(len(P),1))
        col[dist<1.86]=[32,134,127]
        col[(dist>1.86)&(dist<2.16)]=[43,157,152]
        col[(dist>2.16)&(dist<2.51)]=[174,202,208]
        col[dist>4.41]=[62,209,188]
        return col
    return (v,d['f'],style)
def mod(key,k):
    if key=='under':d=np.load(w/f'rose_under_{k}.npz')
    else:d=mesh(key,k)
    v,t=d['p'],d['f'];i=int(d['base'])
    return [(v,t[:i],dict(RL=[201,112,81],BL=[235,183,94],FL=[103,169,225])[k]),(v,t[i:],[39,158,151])]
def main():
    start(1750,1010)
    txt(35,30,40,'ASH-12   /   传说护木与侧轨换位')
    txt(36,95,19,'同一枪身、同一视角。橙色为上一版侧轨，青色为新短轨。图中都已隐藏挂件，以便看清轨道与斜槽的交界。',muted,False)
    txt(290,153,21,'原位置   ·   护木截断轨齿',alert);txt(1014,153,21,'换位后   ·   短轨落在连续实面',cool)
    for j,(key,title,name0,detail1,detail2) in enumerate([('EX_L','蚀日','ECLIPSE-X','双侧短轨上移','轨背沿斜肩收窄'),('RL_L','蔷薇线','ROSELINE','主侧轨上移','副槽沿用前底轨')]):
        y=191+j*380
        box(24,y,253,y+365)
        txt(41,y+73,30,title);txt(41,y+121,17,name0,muted)
        txt(41,y+214,21,detail1,cool);txt(41,y+258,18,detail2,ink,False)
        for col in range(2):
            scene=use_body(j+1,not col)+([rail(key)] if col else [old(j+1)])
            panel(268+737*col,y,722,365,scene,3.44,[9,22,-7],[1.,-.073,.092])
    txt(36,965,17,'基于现有模型的几何试排。原护木外壳、斜槽、散热窗与下方装饰均保留。正式游戏尚未改动。',muted,False)
    done('ASH12_Rail_R2')
def loadouts():
    start(1752,1212)
    txt(32,28,39,'ASH-12   /   R3 一体夹爪装配比较')
    txt(34,91,19,'蓝色为手电，金色为赐福镭射，橙色为红色镭射，青色为轨道与一体夹爪。',muted,False)
    txt(324,151,21,'导轨位置',cool);txt(1031,151,21,'挂件装配',cool)
    for j,key in enumerate(['EX_L','RL_L','RL_Nose']):
        y=190+j*317
        i=1 if not j else 2
        box(24,y,290,y+302)
        txt(43,y+42,23,['蚀日','蔷薇线   A','蔷薇线   B'][j],ink)
        txt(43,y+95,28,['双侧上移','上移至护木肩部','前移至枪口侧面'][j],cool if j!=2 else warm)
        txt(43,y+170,17,['两侧使用同一高度','主、副挂件前后错开','两个挂件都靠前'][j],ink,False)
        txt(43,y+205,17,['保持两侧双挂','保留前端底轨','让出原护木侧面'][j],muted,False)
        for c in (0,1):
            scene=use_body(i)+[rail(key)]
            if i==1:scene+=[rail('EX_R')]
            if c:scene+=mod(key,'RL' if i==1 else 'BL')+mod('EX_R' if i==1 else 'under','FL')
            if i==1 and c:opts=(2.05,[0,26,1],[.15,.01,1],[-1,0,0])
            elif i==1:opts=(2.54,[0,30,-8],[1,-.17,.28],[0,0,1])
            else:opts=(1.98,[0,83,-19],[1,-.14,.04],[0,0,1])
            panel(304+716*c,y,700,302,scene,*opts)
    txt(34,1158,17,'侧轨本身已避开斜槽。挂件外壳在部分角度仍可能遮住开孔，B 方案可保留更多护木侧面的视野。',muted,False)
    done('ASH12_Placement_R2')
if __name__=='__main__':main();loadouts()
