from pathlib import Path
import numpy as np,sys,json
here=Path(__file__).resolve().parent
root=here.parents[2]
work=root/'Work'/here.name
out=Path('F:/FPSGAMEData/ArtReviews/Weapons')/here.name
store=Path('F:/FPSGAMEData/ArtProduction')/here.name
source=store.parent/'ResonancePose_20261220/Game_R2'
grips=['angled','canted','tactical_vertical','vertical','prism']
tags=['RL','BL','FL']
cn=['原厂','晨曦裁决','星陨仪轨']
gripnames=['人体工学握把','45°侧倾握把','战术垂直握把','垂直握把','棱镜阻手器']
def raw(path):
    with path.open('rb') as f:
        n,t=np.fromfile(f,'<i4',2)
        v=np.fromfile(f,'<f4',n*3).astype('d').reshape(-1,3)
        b=np.fromfile(f,'<i4',t).reshape(-1,3)
    return v,b
def body(k):
    return raw(source/'Input/Work'/f'm16a2_{k}/body.bin')
def geom(k):
    return raw(work/(k+'.bin'))
def mounted(k,t):
    # TacticalDeviceComponent::M16BottomRailMount, cm scaled to root-local millimetres.
    v,b=geom(t+str(k))
    v-=[22.937,{'RL':319.7367,'BL':312.4774,'FL':319.0261}[t],76.0058 if t=='FL' else 75.9994]
    return v[:,[2,1,0]]*[1.,1.,-1.]+[-.03821,445.,(56.5 if k else 63.2)-.02],b
def crop(mesh,lo,hi):
    v,b=mesh
    q=v[b];j=b[((q.max(1)>=lo)&(q.min(1)<=hi)).all(1)]
    u,w=np.unique(j.ravel(),return_inverse=True)
    return v[u],w.reshape(-1,3)
def rings():
    for path in sorted(work.glob('*.bin')):
        if path.stem.startswith(('Ring','Spin','Orb')):
            v,b=geom(path.stem)
            yield (v+[-.04,172.,93.5],b)
def projection():
    sys.path.insert(0,str(here.parent/'QBZ191TacticalReview_20261219'))
    from project import project
    return project
if __name__=='__main__':
    from PIL import Image
    project=projection()
    im=Image.new('RGB',(1340,810))
    for k in range(3):
        geo=[(*body(k),[156,177,192])]+([(*q,[160,136,106]) for q in rings()] if k==2 else [])
        sub=geo+[(*geom('angled'),[196,133,86]),(*mounted(k,'RL'),[91,174,187])]
        im.paste(project(sub,700,270,1.26,[0,357,33],[1,-.01,-.07],[0,0,1]),(0,270*k))
        im.paste(project(geo,640,270,1.43,[0,365,66],[.42,-.13,-1],[1,0,0]),(700,270*k))
    im.save(work/'projection.png')
