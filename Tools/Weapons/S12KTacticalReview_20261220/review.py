"""S12K model inspection boards · orthographic geometry only."""
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
import sys,numpy as np,os,json
here=Path(__file__).resolve().parent;root=here.parents[2];w=root/'Work'/here.name
out=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction')).parent/'ArtReviews/Weapons'/here.name
sys.path.insert(0,str(here.parent/'QBZ191TacticalReview_20261219'))
from project import project
bg='#0c141c';panel='#19222d';fg='#eff6fd';muted='#afc0cf';teal='#6edeca';amber='#ffbb78';rose='#ff8978'
steel=(144,168,187);poly=(111,133,154);hand=(221,151,93);hot=(255,63,44);grip=(191,150,111)
devices={'RL':(78,204,183),'BL':(191,158,228),'FL':(85,178,227)}
seats=json.loads((out/'measurements.json').read_text('utf8'))['seat']
trial=json.loads((out/'trial.json').read_text('utf8'))
@lru_cache(None)
def geo(k):
    z=np.load(w/(k+'.npz'));p=z['p'][0] if k=='base_skin' else z['p']
    return p,z['f']
def stage(devs=(),pose=False,shift=False,handle=None):
    draw=[(*geo('shell'),steel)]
    if handle:draw.append((*geo(handle),grip))
    if pose:
        p,f=geo('base_skin');h=np.zeros(len(f),bool)
        if not shift:
            for k in devs:h[np.load(w/(k+'_cut.npz'))['hand']]=True
        draw.extend([(p,f[~h],hand),(p,f[h],hot)])
    for k in devs:
        q,t=geo(k);m=np.zeros(len(t),bool)
        if shift:q=q+trial[k]['visual_offset_mm']

        draw.extend([(q,t[~m],devices[k[:2]]),(q,t[m],hot)])
    return [(p,f,c)for p,f,c in draw if len(f)]
@lru_cache(None)
def font(sz,b):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',sz)
def label(x,y,s,z=20,c=fg,b=False):d.text((x,y),s,font=font(z,b),anchor='lm',fill=c)
def board(height,idx,title,intro):
    global im,d
    im=Image.new('RGB',(1760,height),bg);d=ImageDraw.Draw(im)
    label(35,49,'S12K   /   '+title,36,fg,True);label(1450,51,'LOD 0     •     '+idx+'   /   02',20,teal,True)
    label(37,101,intro,21,muted)
def card(x,y,width,height,title,sub,draw,scale,c,e,u,col=fg):
    d.rounded_rectangle([x,y,x+width,y+height],radius=14,fill=panel)
    label(x+22,y+30,title,23,col,True)
    # Keep hidden intersections visible in projection. Orthographic depth changes
    # only the drawing order, never the XY coordinates on the plate.
    ray=np.array(e,dtype=float)
    plot=[(v+ray*140. if col==hot else v,index,col)for v,index,col in draw]
    im.paste(project(plot,width-8,height-98,scale,c,e,u),(x+4,y+53))
    label(x+21,y+height-25,sub,19,muted)
def poses():
    board(1198,'01','双侧战术挂件与左手','按当前游戏模型投影。橙色为无前握把时的左手，红色透视标出与挂件相交的手部三角面。下排只试排位置，未制作新夹座。')
    for i,(tag,dev,eye,up) in enumerate([('战术位 Ⅰ','RL1',[1,-.24,.23],[0,0,1]),('战术位 Ⅱ','FL2',[-1,.23,.31],[0,0,1])]):
        x=30+860*i;y=141
        card(x,y,840,300,tag+'   ·   护木侧面','防滑菱纹和外缘均属于护木，侧面没有独立导轨。',stage(),2.04,[.8,309,46],eye,up)
        kind='红色镭射' if not i else '战术手电'
        card(x,y+317,840,343,'现用位置   /   '+kind,'待机、瞄准，以及战术冲刺进出阶段均有手部交叉。',stage([dev],True),2.84,[.8,348,26],eye,up,rose)
        card(x,y+677,840,310,'前移试排   /   '+kind,'外壳已避开握持区，旧夹座随之悬出。需要重做接合面。',stage([dev],True,True),2.84,[.8,348,26],eye,up,teal)
    label(35,1162,'只读检查    /    上排与中排使用现用资产。下排为离线试排，未调整手指、枪械或游戏内挂点。',19,muted)
    im.save(out/'S12K_Rails.png')
def details():
    board(1200,'02','夹座与前握把','间隙是挂件向护木试移至首次接触的距离。下排标注握把向下试移至网格分离的距离，含内部嵌合。单位为模型毫米。')
    for i,(k,title) in enumerate([('RL','红色镭射  RL-01'),('BL','赐福镭射  BL-01'),('FL','战术手电  FL-01')]):
        x=29+i*572
        a,b=[-seats[k+str(j)]['shift_out_mm']for j in [1,2]]
        card(x,138,556,328,title,f'夹座间隙    Ⅰ   {a:.3f}       Ⅱ   {b:.3f}',stage([k+'1',k+'2']),1.81 if k=='FL' else 2.40,[.8,350,44],[.13,-.24,-1],[0,1,0])
        for j in [1,2]:
            t=np.load(w/(k+str(j)+'_gap.npz'))
            y=486+(j-1)*115
            gap=t['gap'].T[::-1];h,p=gap.shape
            color=np.zeros((h,p,3),'uint8');color[:]=[28,39,51]
            for limit,rgb in [(6,(49,77,106)),(2,(71,111,147)),(.5,(108,162,185)),(.12,(102,232,202))]:color[gap<=limit]=rgb
            im.paste(Image.fromarray(color).resize((499,108),Image.Resampling.NEAREST),(x+53,y))
            label(x+9,y+51,'Ⅰ' if j==1 else 'Ⅱ',19,fg,True)
    for x,c,t in [(36,'#66e8ca','≤ 0.12'),(219,'#6ca2b9','0.12 – 0.50'),(436,'#476f93','0.50 – 2.00'),(677,'#314d6a','2.00 – 6.00')]:
        d.rectangle((x,737,x+24,751),fill=c);label(x+36,744,t,18)
    label(939,744,'沿侧向采样的间隙图。三款夹座均缺少与护木咬合的轨道。',18,muted)
    for i,(k,title) in enumerate(zip(['angled','canted','tactical_vertical','vertical','prism'],['人体工学','45° 侧倾','战术垂直','垂直','棱镜阻手器'])):
        card(29+i*343,790,329,339,title,'向下分离  %.2f mm'%seats[k]['shift_out_mm'],stage(handle=k),1.39 if k=='angled' else 1.8,[0,298,-43 if k=='angled' else -21],[1,-.27,-.36],[0,0,1],amber)
    label(34,1167,'五种握把顶座均与护木相交，建议只修顶座与承托面。各挂件与握把之间未发现相交。',20,muted)
    im.save(out/'S12K_Contact.png')
poses();details()
