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
canvas(1750,1200)
text(32,31,43,'A762   /   导轨与夹座   ·   R1',bold=True)
text(34,98,20,'按 UE 保存后的网格分色显示。蓝绿为导轨和承托件，棕色为握把，蓝色为手电，橙色为红镭射，金色为赐福。',sub)
for x,txt in [(34,'枪身与挂位'),(297,'护木结构'),(772,'手电与握把  ·  侧视'),(1251,'双挂俯视  /  底挂仰视')]:text(x,160,21,txt,ink,True)
notes=[('保留双挂','左右各一条七齿短轨','底面保留给握把'),('保留双挂','沿用前方五齿短轨','加宽夹座，露出线圈'),('底部单挂','前段挂件，后段握把','保留两侧紫晶窗')]
for i,label in enumerate(labels):
    top=202+306*i
    box(24,top,268,top+292)
    text(41,top+39,24,labels_cn[i],bold=True)
    text(41,top+87,36,notes[i][0],aqua if i!=2 else yellow,True)
    text(41,top+180,18,notes[i][1],ink)
    text(41,top+216,18,notes[i][2],sub)
    body=layer(raw(source(base,i,1)/'receiver.bin'),identify)
    fore=layer(load('angled_result'),grip)
    cov=[layer(load(label+'_rail'),cyan)] if i!=2 else []
    y0,scale=(279,2.03) if not i else (336,1.39)
    draw(282,top,469,292,[body,fore]+cov,scale,[0,y0,41],[1,-.14,.12],[0,0,1])
    y0,scale=(279,2.01) if not i else (342,1.36)
    draw(764,top,469,292,[body,fore]+cov+[layer(load(label+'_light1'),blue)],scale,[0,y0,33],[1,-.04,.01],[0,0,1])
    if i!=2:
        parts=[layer(load(label+('_red1' if not i else '_gold1')),orange if not i else gold),layer(load(label+'_light2'),blue)]
        draw(1246,top,479,292,[body,fore]+cov+parts,1.79 if i==0 else 1.66,[0,296 if not i else 380,59],[.04,-.03,1],[-1,0,0])
    else:
        draw(1246,top,479,292,[body,fore,layer(load(label+'_gold1'),gold)],1.66,[0,346,34],[.02,-.03,-1],[1,0,0])
text(32,1144,18,'以共振二代为例。右列前两行是双挂俯视，末行为底轨仰视。图为离线几何投影，实际材质与手部动画请以游戏为准。',sub)
done('A762_Contact_R1')
