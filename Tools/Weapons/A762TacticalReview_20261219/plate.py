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
def layer(model,col):
    v,f=model
    return (side(v),f,col)
def identify(c):
    rgb=np.tile(np.array([145,162,180]),(len(c),1))
    x,y,z=abs(c[:,0]-.56),c[:,1],c[:,2]
    if i==0:
        zone=(x>13)&(y>258)&(y<348)&(abs(z-59)<5)
    elif i==1:
        zone=(x>22.7)&(y>375)&(y<449)&(z>45)&(z<57)
        rgb[(x<15)&(abs(z-75)<13)&((abs(y-392)<18)|(abs(y-440)<18))]=[221,143,89]
    else:
        zone=(y>360)&(y<453)&(z<30.36)&(x<9.45)
        rgb[(x>13)&(x<21.8)&(y>218)&(y<452)&(z>50)&(z<68)]=[172,125,245]
    rgb[zone]=[56,222,204]
    return rgb
grip=[181,129,83]; blue=[106,181,237];gold=[242,185,84];orange=[234,118,78];cyan=[54,209,189]
canvas(1750,1200)
text(32,31,43,'A762   /   战术挂点排查',bold=True)
text(34,98,20,'蓝绿为挂位与试排底座，棕色为前握把，蓝色为手电，橙色为红镭射，金色为赐福镭射。',sub)
for x,txt in [(34,'建议'),(297,'护木结构'),(772,'装配试排  ·  侧视'),(1251,'双挂俯视  /  底挂仰视')]:text(x,160,21,txt,ink,True)
notes=[('保留双挂','两侧槽口补短轨','底挂会撞前握把'),('保留双挂','前移到现有侧轨','加宽夹座，露出线圈'),('底部单挂','前段装设备，后段握持','让出两侧紫晶窗')]
for i,label in enumerate(labels):
    top=202+306*i
    box(24,top,268,top+292)
    text(41,top+39,24,labels_cn[i],bold=True)
    text(41,top+87,36,notes[i][0],aqua if i!=2 else yellow,True)
    text(41,top+180,18,notes[i][1],ink)
    text(41,top+216,18,notes[i][2],sub)
    body=layer(raw(source(base,i,1)/'receiver.bin'),identify)
    fore=layer(load(label+'_angled_foregrip1'),grip)
    cov=[layer(load('proxy' if i==0 else 'pads'),cyan)] if i!=2 else []
    y0,scale=(279,2.03) if not i else (336,1.39)
    draw(282,top,469,292,[body,fore],scale,[0,y0,41],[1,-.14,.12],[0,0,1])
    y0,scale=(279,2.01) if not i else (342,1.36)
    draw(764,top,469,292,[body,fore]+cov+[layer(load(label+'_main_light'),blue)],scale,[0,y0,33],[1,-.04,.01],[0,0,1])
    if i!=2:
        parts=[layer(load(label+'_main_'+('red' if not i else 'gold')),orange if not i else gold),layer(load(label+'_other_light'),blue)]
        draw(1246,top,479,292,[body,fore]+cov+parts,1.79 if i==0 else 1.66,[0,296 if not i else 380,59],[.04,-.03,1],[-1,0,0])
    else:
        draw(1246,top,479,292,[body,fore,layer(load(label+'_main_gold'),gold)],1.66,[0,346,34],[.02,-.03,-1],[1,0,0])
text(32,1144,18,'基于 UE 的 LOD0 网格离线试排。原厂短轨和电磁夹座用简化体表示，握把按贴合高度调整。未修改游戏。',sub)
done('A762_seats')
canvas(1620,1510)
text(34,30,40,'A762   /   现有夹座与护木',bold=True)
text(36,94,19,'UE 网格按安装面朝下排列。数值为沿挂点法向移到接触边界所需的距离，单位为游戏模型毫米。',sub)
for c,(n,col) in enumerate([('红色镭射','#ed996e'),('赐福镭射',yellow),('战术手电',aqua)]):
    text(313+434*c,151,23,n,col,True)
for i,label in enumerate(labels):
    for s in (1,2):
        v,f=raw(source(base,i,s)/'receiver.bin')
        y=194+(2*i+s-1)*207
        box(24,y,280,y+196)
        text(42,y+55,24,labels_cn[i],bold=True)
        text(42,y+110,20,['主槽','副槽'][s-1],sub)
        for j,k in enumerate(types):
            p,t=device(w,i,s,k);x=296+j*434
            foot=p[p[:,0]<p[:,0].min()+.68]
            ctr=(foot.max(0)+foot.min(0))*.5
            ctr[0]+=1.87
            data=fit[label]['geometry'][k+str(s)];d=data['normal_delta']
            r=abs(d)
            if d>0:txt='相交   ·   外移 %.2f'%r;col=red
            elif k=='light':txt='间隙   ·   内收 %.2f'%r;col=yellow
            else:txt='近贴   ·   内收 %.3f'%r;col=aqua
            box(x,y,x+418,y+196)
            draw(x,y,418,145,[(side(v),f,[144,160,176]),(side(p),t,[[231,133,86],[239,184,89],[61,195,181]][j])],5.82,side(ctr),[.016,-.036,-1],[1,0,0])
            text(x+19,y+155,19,txt,col,True)
text(34,1450,18,'外移量用于比较装配偏差，不等同于穿模深度。近贴也可能仅接触曲面或护板，仍需专用夹座。',sub)
done('A762_contact')
