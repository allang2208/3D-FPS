"""Contact diagrams in the common skinned frame. Poses are not authored assets."""
import sys,json
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.append(str(Path(__file__).resolve().parent.parent/'A762TacticalReview_20261219'))
from project import project
from common import *
from PIL import Image,ImageDraw,ImageFont
src,w,batch,base,out=map(Path,sys.argv[1:6])
fit=json.loads((batch/'fit.json').read_text())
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
def layer(model,col):
    v,f=model
    return (side(v),f,col)
def identify(c):
    rgb=np.tile(np.array([145,162,180]),(len(c),1))
    x,y,z=abs(c[:,0]-.56),c[:,1],c[:,2]
    if i==0:
        zone=(x>22)&(y>258)&(y<348)&(abs(z-59)<5)
    elif i==1:
        zone=(x>22.7)&(y>375)&(y<449)&(z>45)&(z<57)
        rgb[(x<15)&(abs(z-75)<13)&((abs(y-392)<18)|(abs(y-440)<18))]=[221,143,89]
    else:
        zone=(y>360)&(y<453)&(z<30.36)&(x<9.45)
        rgb[(x>13)&(x<21.8)&(y>218)&(y<452)&(z>50)&(z<68)]=[172,125,245]
    rgb[zone]=[56,222,204]
    return rgb
grip=[181,129,83]; blue=[106,181,237];gold=[242,185,84];orange=[234,118,78];cyan=[54,209,189]
# The same ortho conventions as the preliminary A762 study. Read saved geometry only.
def local(point,s):
    if s=='bottom':return np.c_[-point[:,2],point[:,1],point[:,0]]
    return point if s==1 else point*[-1,1,-1]
def devices(k,label,i,slot,scene):
    sideNum=1 if slot=='bottom' else slot
    q,h=load(label+'_'+k+str(sideNum))
    xyz=local(q,slot)
    strip=xyz[xyz[:,0]<xyz[:,0].min()+.15]
    ctr=(strip.max(0)+strip.min(0))*.5+[1.15,0.,0.]
    return [layer((local(p,slot),t),c) for p,t,c in scene]+[layer((xyz,h),dict(red=orange,gold=gold,light=blue)[k])],side(ctr)
canvas(1640,1292)
text(32,26,38,'A762   /   五个挂位的接触面',bold=True)
text(33,87,18,'每个挂位按夹座在上、导轨在下排列。蓝绿为新增导轨与转接板，浅灰为原枪身。',sub)
for j,(n,c) in enumerate([('红色镭射','#ee9267'),('赐福镭射',yellow),('战术手电','#80bbf3')]):text(306+441*j,141,21,n,c,True)
for row,(i,s) in enumerate([(0,1),(0,2),(1,1),(1,2),(2,'bottom')]):
    label=labels[i];y=185+210*row
    scene=[(*raw(source(base,i,1)/'receiver.bin'),[149,166,180])]
    if i<2:scene+=[(*load(label+'_rail'),cyan)]
    box(22,y,280,y+197)
    text(42,y+50,23,labels_cn[i],bold=True)
    text(42,y+107,19,'底轨前段' if s=='bottom' else ('主槽' if s==1 else '副槽'),sub)
    for j,k in enumerate(types):
        parts,ctr=devices(k,label,i,s,scene)
        draw(294+441*j,y,429,197,parts,6.56,ctr,[.07,-.08,-1],[1,0,0])
text(32,1246,17,'按导入后 LOD0 网格和各自的装配变换离线投影。相邻轨齿之间的凹槽为保留的造型。',sub)
done('A762_Bearings_R1')
canvas(1650,1170)
text(32,30,38,'A762   /   五款前握把夹座',bold=True)
text(33,95,19,'蓝绿为改后的安装件，棕色为保留的握把。统一使用原有握把挂点和手部动作。',sub)
for j,x in enumerate(labels_cn):text(282+451*j,152,21,x,ink,True)
for row,key in enumerate(['angled','canted','vertical','tactical_vertical','prism']):
    y=194+183*row
    box(21,y,253,y+172)
    text(38,y+54,22,['共振二代','45° 斜握把','垂直握把','战术垂直握把','棱镜止动器'][row],bold=True)
    text(38,y+93,16,['压低顶盖','重制前后夹脚','保留握持区','保留握持区','保留握持区'][row],sub)
    for i,label in enumerate(labels):
        scene=[layer(raw(source(base,i,1)/'receiver.bin'),[138,158,175])]
        if i<2:scene+=[layer(load(label+'_rail'),[111,132,152])]
        scene+=[layer(load(key+'_original'),grip),layer(load(key+'_seat'),cyan)]
        draw(265+455*i,y,443,172,scene,4.20,[0,300,25.2],[1,-.23,-.1],[0,0,1])
text(32,1125,17,'当前枪身、握把和夹座的模型分色图。未显示左手，实际握持动作需在游戏内确认。',sub)
done('A762_Grips_R1')
