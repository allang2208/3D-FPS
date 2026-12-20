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
def mod(i,slot,tag):
    a=np.load(w/f'{names[i]}_{slot}_{tag}.npz')
    v,t,cut=a['p'],a['f'],int(a['base'])
    if i==1 and slot=="other":v=v+[0.,0.,4.]
    return [(v,t[:cut],dict(RL=red,BL=gold,FL=blue)[tag]),(v,t[cut:],jaw)]
def receiver(i,grip='angled',left='laser',right='laser',mat=steel):
    if i==0:v,f=geo(0)
    else:
        v,f=fetch(f'assembly_{i}_{left}_{right}_{grip}')
        if mat==paint:
            # Highlight the two actual material sections only.
            shell=fetch(f'cover_{i}_{right}')
            def frame_color(c):
                colors=np.tile(steel,(len(c),1))
                if i==2:colors[(c[:,2]<-50.)&(abs(c[:,0])<16.7)&(c[:,1]>76.)&(c[:,1]<185.)]=jaw
                return colors
            streams=[(*shell,frame_color)]
            if left:streams.append((*fetch(f'{i}_{left}_side1'),jaw))
            if right:
                a,b=fetch(f'{i}_{right}_side2')
                streams.append((a+([0.,0.,4.] if i==1 else [0,0,0]),b,jaw))
            return streams
    return [(*crop(v,f,[-112,-225,-143],[130,233,115]),mat)]
def grip(i):return [(*geo(i,grips[0]),brown)]
def paint(c):
    x,y,z=c.T
    if i==2:sel=(((x>25.5)&(y>=-24)&(y<88)&(abs(z-.7)<11.1))|((abs(x)<16.5)&(y>75)&(y<184)&(z<-50.1)))
    else:sel=(abs(x)>[24.6,24.5][i])&(y>=-24)&(y<88)&(abs(z-.7)<11.1)
    pal=np.tile(steel,(len(x),1));pal[sel]=jaw
    return pal
start(1736,1240)
txt(31,31,43,'ASH-12   /   原厂与两款传说的战术挂位')
txt(33,99,19,'青色标出导轨或一体夹爪，棕色为共振二代前握把，蓝色为手电，橙色为红镭射，金色为赐福镭射。',muted,False)
for x,k in [(34,'建议'),(339,'装备后可用的导轨'),(1034,'R3 一体夹爪试排')]:txt(x,156,22,k)
rows=[('原厂','有条件双挂','两侧已有实体短轨','无握把时需重做托手姿势'),('蚀日   ECLIPSE-X','保留双挂','按安装后显现的侧轨适配','两侧前移，副轨抬高'),('蔷薇线   ROSELINE','侧挂＋底挂','主槽沿用侧轨','副槽移至集成枪口下方')]
for i,row in enumerate(rows):
    y=202+321*i
    box(24,y,307,y+306)
    txt(42,y+45,23,row[0]);txt(42,y+104,35,row[1],warm if i==0 else cool)
    txt(42,y+196,18,row[2],ink,False);txt(42,y+238,18,row[3],muted,False)
    R=receiver(i,right='' if i==2 else 'laser',mat=paint)
    panel(319,y,684,306,R+grip(i),1.87 if i<2 else 1.59,[0,28 if i<2 else 58,-14],[1,-.073,-.125])
    scene=receiver(i,right='' if i==2 else 'flashlight',mat=paint)+grip(i)
    scene+=mod(i,'main','RL' if i==0 else 'BL')
    scene+=mod(i,'other' if i!=2 else 'under','FL')
    if i<2:panel(1015,y,695,306,scene,1.86,[0,23,-5],[.041,-.083,1],[-1,0,0])
    else:panel(1015,y,695,306,scene,1.60,[0,67,-27],[1,-.10,-.094])
txt(31,1180,18,'原厂与蚀日右图为俯视，蔷薇线为侧视。图为静态模型试排，保留原有握把位置。尚未改变正式游戏。',muted,False)
save('ASH12_layout')
start(1654,1066)
txt(33,31,40,'ASH-12   /   无前握把时的左手避让')
txt(33,99,19,'棕色为 Oden 静态手套网格。左列展示目前副槽的冲突位置，右列展示避让方案。',muted,False)
txt(338,152,20,'当前副槽   /   赐福镭射',alert);txt(991,152,20,'替代位置   /   同一持枪姿势',cool)
for i,title in enumerate(['上轨单挂备选','前移并抬高副轨','前底轨副挂']):
    y=197+266*i;box(24,y,298,y+251)
    txt(42,y+48,23,cn[i]);txt(42,y+100,29,title,warm if not i else cool)
    txt(42,y+174,17,['须评估瞄准视野','副侧短轨试升 4 mm','同时保留主侧挂'][i],muted,False)
    scene=receiver(i,'','laser','laser')+[(*surface(i,'base'),hand)]
    panel(312,y,647,251,scene+[(*unit(i,2,'gold'),gold)],2.24,[0,22,-12],[-1,.12,.19])
    new=receiver(i,'','laser','laser' if i!=2 else '')+[(*surface(i,'base'),hand)]
    if i==1:
        a,b=fetch('1_laser_side2')
        new=[(*fetch('1_laser_skin'),steel),(*fetch('1_laser_side1'),steel),(a+[0.,0.,4.],b,steel),(*surface(i,'base'),hand)]
    new+=mod(i,['top','other','under'][i],'BL' if i<2 else 'FL')
    if i:new+=mod(i,'main','RL')
    panel(973,y,656,251,new,[1.43,2.09,1.55][i],[0,[0,18,68][i],[.5,-17,-36][i]],[-1,.115,.06] if i<2 else [-1,.06,-.31])
txt(31,1010,17,'上轨单挂是保留原厂托手姿势的备选。原厂若保留双侧挂点，仍需重新安排手指接触面。',muted,False)
save('ASH12_hand')
start(1658,1500)
data=json.loads((out/'current.json').read_text())
txt(31,29,39,'ASH-12   /   当前装配偏差')
txt(32,93,19,'导轨在下，挂件在上。按现用挂件和装备时显示的护木形态测量，单位为游戏模型毫米。',muted,False)
for j,k in enumerate(['红色镭射','赐福镭射','战术手电']):txt(299+j*455,147,21,k,ink)
for i,n in enumerate(names):
    for s in (1,2):
        y=190+(2*i+s-1)*204
        box(22,y,259,y+194);txt(41,y+47,24,cn[i]);txt(41,y+105,19,'主槽' if s==1 else '副槽',muted)
        for j,k in enumerate(kinds):
            x=270+j*460
            info=data[n]['devices'][k+str(s)]
            v,t=geo(i) if not i else fetch(f'{i}_'+('flashlight' if k=='light' else 'laser'))
            p,g=unit(i,s,k)
            side=1 if s==1 else -1
            v=v*[side,1,side];p=p*[side,1,side];v,t=crop(v,t,[12,-81,-34],[61,81,34])
            d=info['shift_mm']
            label=('相交  ·  外移 %.2f'%d) if d>0 else ('悬空  ·  内收 %.2f'%(-d)) if d<-.15 else ('近贴  ·  内收 %.3f'%(-d))
            box(x,y,x+448,y+194)
            panel(x,y,448,140,[(v,t,steel),(p,g,[red,gold,blue][j])],5.55,[2.5+(31.7 if i==0 else 27.6),1.,0.],[.03,-.03,-1],[1,0,0])
            txt(x+17,y+152,18,label,alert if d>0 else warm if d<-.15 else cool)
txt(33,1442,18,'内收、外移是沿安装面法向移动到首次接触边界的距离。可能仅部分区域发生相交，数值不代表整块夹座的穿入深度。',muted,False)
save('ASH12_contact')
