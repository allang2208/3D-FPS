"""Project the actual single housing and the previous two-part assembly in the same frame."""
from common import *
sys.path.append(str(Path(__file__).resolve().parents[2]/'QBZ191TacticalReview_20261219'))
from project import project
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
from scipy.spatial import cKDTree
old=batch.parent/'Wrap_R2'
plan=json.loads((batch/'Inputs/plan.json').read_text())
solution=json.loads((batch/'placements.json').read_text())
files={name(d):d for d in body_files()}
labels={'A762':['原厂','电磁加速','魔力紫水晶'],'QBZ191':['原厂','碳纤维螺旋过热','散热鳞甲'],'M4':['原厂','霜穹秘仪','能量加速'],'HK416':['原厂','寂静猎手','液压重锤']}
device_cn={'RL':'红色镭射','BL':'赐福镭射','FL':'战术手电'}
S=2;ink='#f1f4f6';sub='#afbdca';aqua='#79dfd4';gold='#f0ba76';body=[132,149,166];palette={'RL':[206,113,76],'BL':[225,181,103],'FL':[101,165,207]}
@lru_cache(None)
def font(n,b):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',int(n*S))
def canvas(width,height):
    global fig,draw
    fig=Image.new('RGB',(width*S,height*S),(12,19,28));draw=ImageDraw.Draw(fig)
def txt(x,y,n,t,c=ink,b=True):draw.text((int(x*S),int(y*S)),t,fill=c,font=font(n,b),anchor='lt')
def save(n):fig.resize((fig.width//S,fig.height//S),Image.Resampling.LANCZOS).save(review/(n+'.png'))
def getparts(st,tag,view):
    key=st+'_'+tag;folder=files[st];row=plan[key];sg=sense(st)
    ref=row['ref'];kind=row['kind']
    if view=='old':
        f=old/'Fitted'/folder.name
        d=json.loads((old/'calibrated.json').read_text())[st+'_RL']['lift']
        q,t=part(f,kind);a,b=part(f,kind+'_jaw')
        d=np.array([d,0,0])-ref
        return q+d,t,a+d,b
    if view=='saved' or view=='final':
        p,t,ids=fixture(batch/'SavedLOD0'/(key+'.bin'))
        origin=solution[key]['datum']
        if view=='final':
            mounted,faces=raw(batch/'Game'/folder.name/(kind+'.bin'))
            if len(t)!=len(faces):raise RuntimeError(key)
            p=mounted;origin=solution[st+'_RL']['datum']
            # Triangle order matches the saved static mesh sections in the unmodified LOD0.
            t=faces
        p=(p-origin)*sg
        return p,t[ids==0],p,t[ids==1]
    a,b=get(w/(key+'_shell.npz'));q,t=get(w/(tag+'_bare.npz'))
    return (q-solution[key]['datum'])*sg,t,(a+[solution[key]['dx'],0.,0.])*sg,b
def panel(x,y,width,height,st,tag,view,full=False):
    fold=files[st];key=st+'_'+tag;rec=plan[key];ref=rec['ref']
    v,t=part(fold,'receiver');v,t=clip(v-ref,t,[-62,-132,-44],[19,132,44])
    p,g,a,f=getparts(st,tag,view)
    if view!='old':
        rawgeo=np.load(w/(key+'_shell.npz'))
        centers=(rawgeo['p'][rawgeo['f']].mean(1)+[solution[key]['dx'],0.,0.])*sense(st)
        idx=cKDTree(centers)
        trim=np.clip(((1-rawgeo['uv'][:,:,1].mean(1))*8).astype(int),0,7)
        palette=np.array([[64,154,154],[51,105,114],[144,205,212],[100,154,172],[18,32,41],[223,164,83],[195,99,53],[180,202,210]])
    def tint(C):
        if view=='old':return np.tile([75,128,156],(len(C),1))
        mask=trim[idx.query(C)[1]]
        return palette[mask]
    scene=[(v,t,[138,153,169]),(p,g,[106,121,139] if tag!='BL' else [131,121,104]),(a,f,tint)]
    sign=1 if st.startswith('HK416') else -1
    if st=='QBZ191_0_2':sign=1
    wide=max(89,rec['end']-rec['start']+15.5)
    if full:wide=max(wide,131 if tag=='FL' else 107.)
    ctr=[11.8 if full else 6.3,0 if full else (rec['start']+rec['end'])*.5,0]
    viewdir=[.055 if full else .0,-.043 if full else 0,sign]
    im=project(scene,width*S,height*S,width*S/wide,ctr,viewdir,[1,0,0],1)
    fig.paste(im,(x*S,y*S))
if __name__=='__main__':
    mode=sys.argv[6] if len(sys.argv)>6 else 'model'
    canvas(1696,1292)
    txt(34,30,40,'挂件安装面重做   /   R3')
    txt(35,97,19,'同一视角对照。蓝色为旧版额外转接板，青色为新版挂件自身的夹爪。颜色仅用于区分结构。',sub,False)
    txt(32,154,21,'枪身与挂件');txt(320,154,21,'R2   原夹座与转接板',gold);txt(1009,154,21,'R3   一体式夹爪',aqua)
    for i,(st,tag) in enumerate([('M4_2_1','RL'),('HK416_1_1','FL'),('QBZ191_2_1','BL'),('A762_0_1','RL')]):
        y=195+i*257
        fam,j,s=st.split('_')
        txt(33,y+52,27,{'M4':'M4A1','QBZ191':'QBZ-191'}.get(fam,fam))
        txt(33,y+102,22,labels[fam][int(j)],sub,False)
        txt(33,y+151,19,device_cn[tag],aqua,False)
        for col,view in enumerate(['old',mode]):panel(283+697*col,y,680,241,st,tag,view)
    txt(34,1245,17,'按装配位置离线投影，未占用的轨齿照常保留。',sub,False)
    if mode=='model':
        fig.resize((fig.width//S,fig.height//S),Image.Resampling.LANCZOS).save(w/'DirectFit_study.png')
    else:save('DirectFit_R3')
    if mode=='model':sys.exit()
    for group in ('M4','HK416','QBZ191','A762'):
        stations=sorted(n for n in files if n.startswith(group+'_'))
        canvas(1676,218+len(stations)*238)
        txt(30,28,38,{'M4':'M4A1','QBZ191':'QBZ-191'}.get(group,group)+'   /   一体夹爪 R3')
        txt(32,89,18,'按设备底座统一观察方向。青色标出重做的安装部位。',sub,False)
        for j,tag in enumerate(device_cn):txt(308+j*459,135,20,device_cn[tag],aqua)
        for i,st in enumerate(stations):
            fam,m,s=st.split('_');top=175+i*238
            txt(30,top+56,23,labels[fam][int(m)])
            single='底挂' if m=='2' and fam!='M4' else '侧挂'
            txt(31,top+103,18,('主槽' if s=='1' else '副槽') if st[:-1]+'2' in stations else single,sub,False)
            for j,tag in enumerate(device_cn):panel(283+j*459,top,449,224,st,tag,mode,True)
        save('DirectFit_'+fam)
