from pose_data import *
sys.path.append(str(root/'Tools/Weapons/QBZ191TacticalReview_20261219'))
from project import project
from PIL import Image,ImageDraw,ImageFont
def font(size,b=True):
    return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',size)
def text(i,pos,txt,size=20,col='#e7eaee',bold=True):
    ImageDraw.Draw(i).text(pos,txt,font=font(size,bold),fill=col)
def label(k):
    m,t=k.rsplit('_',1)
    return dict(m4a1='M4A1',qbz191='QBZ-191',ash12='ASH-12',svch='SVCh',rsh12='RSh-12',m16a2='M16A2',lmg201='LMG-201',pkm_lowpoly='PKM',super90='Super 90',saiga12k='Saiga-12K').get(m,m.upper())+{'0':'','1':'','2':''}[t]+'   '+(cases[k][2].split(' ·')[0].replace('系统','').replace('枪机','').replace('枪身','') if t!='0' else '原厂')
def axes(name):
    return [1.,0.,0.],[0.,0.,1.]
def view(name,kind,W,H,slot='gloves',sign=1,extra=0):
    d=work/name
    g,t=raw(d/'grip.bin');center=(g.min(0)+g.max(0))*.5
    E,U=axes(name)
    E=np.array(E)*sign
    U=np.array(U)
    if extra:E=E+.24*np.cross(U,E)-.15*U
    center=center-U*6
    b,f=trim(*raw(d/'body.bin'),center-190,center+190)
    draw=[(b,f,[109,132,151]),(g,t,[215,156,81])]
    if kind:
        x,y=trim(*raw(d/(kind+'.'+slot)),center-167,center+167)
        draw+=[(x,y,[93,183,179] if kind in ('now','ads') else [153,170,208])]
    return project(draw,W,H,min(W/229,H/156),center,E,U,2)
def sample():
    for name in ['m4a1_0','m4a1_2','qbz191_0','ash12_0','m16a2_0','saiga12k_0']:
        if not (work/name/'now.gloves').exists():continue
        i=Image.new('RGB',(1260,520))
        for j,k in enumerate(['first' if (work/name/'first.gloves').exists() else 'prior','now','']):
            if k and not (work/name/(k+'.gloves')).exists():continue
            for z in (0,1):i.paste(view(name,k,420,260,'gloves',1 if not z else -1), (420*j,260*z))
        i.save(work/(name+'.png'))
if __name__=='__main__':sample()
