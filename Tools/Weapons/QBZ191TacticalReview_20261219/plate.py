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
def marks(p):
    color=np.tile(np.array([146,164,181]),(len(p),1))
    if i==0:high=(abs(p[:,0]-.84)>17.9)&(p[:,1]>309)&(p[:,1]<370)&(p[:,2]>51.7)&(p[:,2]<74.7)
    if i==1:high=(abs(p[:,0]-.6)>15.3)&(p[:,1]>318)&(p[:,1]<382)&(p[:,2]>69)&(p[:,2]<89)
    if i==2:high=(p[:,1]>425)&(p[:,1]<490)&(p[:,2]<57.5)
    color[high]=[69,208,194]
    return color
labels_cn=['原厂','碳纤维螺旋过热','散热鳞甲']
canvas(1650,1310)
text(32,32,42,'QBZ-191   /   战术挂点排查',bold=True)
text(34,99,19,'按实际网格投影，右列仅展示候选位置。两款传说的固定轨座尚未建模。',sub)
text(334,160,22,'护木侧视   ·   蓝绿标记现有轨或建议承载区',aqua,True)
text(986,160,22,'配件试排   ·   橙色为红镭射，金色为赐福',yellow,True)
notes=[('保留双挂','利用前端两条六齿侧轨','夹座前移，手电需修形'),('保留双挂','左右上框补短轨','下挂会挤占握把位置'),('缩减为单挂','固定前罩下方补短轨','避开七片活动鳞甲')]
for i in range(3):
    top=203+345*i
    box(23,top,308,top+329)
    text(39,top+54,25,labels_cn[i],bold=True)
    text(39,top+111,38,notes[i][0],aqua if i<2 else yellow,True)
    text(39,top+200,18,notes[i][1],ink)
    text(39,top+238,18,notes[i][2],sub)
    v,f=raw(source(base,i,1)/'receiver.bin');v=side(v)
    pg,fg=raw(source(base,i,1)/'angled_foregrip1.bin');pg=side(pg)
    items=[(v,f,marks),(pg,fg,[112,91,71])]
    xc=300 if i==0 else 308 if i==1 else 345
    scale=1.91 if i==0 else 1.85 if i==1 else 1.57
    draw(320,top,640,329,items,scale,[0,xc,50],[1,-.08,.2],[0,0,1])
    other=[(v,f,[140,157,175]),(pg,fg,[112,91,71])]
    for k,tag in enumerate((['factory_rail1_red','factory_rail2_gold'],['obsidian_upper1_red','obsidian_upper2_gold'],['argent_lower_red'])[i]):
        p,t=load(tag);other.append((side(p),t,[[240,128,85],[245,191,99]][k]))
    if i<2:draw(972,top,654,329,other,1.94,[0,324,66],[.03,-.048,1],[-1,0,0])
    else:draw(972,top,654,329,other,1.57,[0,345,40],[1,-.093,.082],[0,0,1])
text(34,1257,17,'原厂和螺旋款试排为俯视，鳞甲款为侧视。棕色为前握把。射击、第一人称手部和实际游戏视野未测试。',sub)
done('QBZ191_seats')
canvas(1620,1510)
text(34,30,40,'现有挂位    /    夹座与护木',bold=True)
text(36,94,19,'实物网格按安装面朝下排列。数值为沿挂点法向移到接触边界所需的距离，单位为游戏模型毫米。',sub)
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
            elif r>.15:txt='悬空   ·   内收 %.2f'%r;col=yellow
            else:txt='近贴   ·   内收 %.3f'%r;col=aqua
            box(x,y,x+418,y+196)
            draw(x,y,418,145,[(side(v),f,[144,160,176]),(side(p),t,[[231,133,86],[239,184,89],[61,195,181]][j])],5.82,side(ctr),[.016,-.036,-1],[1,0,0])
            text(x+19,y+155,19,txt,col,True)
text(34,1450,18,'外移量用于比较装配偏差，不等同于穿模深度。近贴也可能仅接触曲面或护板，仍需专用夹座。',sub)
done('QBZ191_contact')
