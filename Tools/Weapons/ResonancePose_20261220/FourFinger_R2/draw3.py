from core import *
sys.path.append(str(root/'Tools/Weapons/QBZ191TacticalReview_20261219'))
from project import project
from PIL import Image,ImageDraw,ImageFont
def sample(n,tag='first',sign=-1,kind='gloves',size=(520,345),angle=0.):
    W,H=size;d=work/n
    g,t=raw(d/'grip.bin')
    center=(g.min(0)+g.max(0))/2-[0,14,12]
    if n=='m4a1_0':center[2]+=2
    h=Hand(n,kind);f=h.f
    if tag=='first':p=h.skin(h.T)
    elif tag=='now':
        a=pose(d/'now.pose')
        p=h.skin(np.array([X(a[b]) for b in names]))
    else:
        m=np.load(w/f'{n}_{tag}.npz');p=m[kind]
        g=np.load(w/f'grip_{n}_{int(m["sc"])}.npz')['p']
    b,r=trim(*raw(d/'body.bin'),center-187,center+187)
    C=[(b,r,[127,145,160]),(g,t,[235,157,74])]
    if kind:C.append((p,f,[156,174,204] if tag=='first' else [109,202,187] if tag!='now' else [151,162,178]))
    return project(C,W,H,min(W/206,H/174),center,[sign,-.15+angle,-.15],[0,0,1],2)
if __name__=='__main__':
    n=sys.argv[1];tags=sys.argv[2:]
    out=Image.new('RGB',(520*len(tags),690))
    for i,k in enumerate(tags):
        for j in [0,1]:out.paste(sample(n,k,2*j-1),(520*i,j*345))
    out.save(w/(n+'_group.png'))
