from touch import *
from contact import *
from scipy.ndimage import gaussian_filter1d
from itertools import product
p=np.load(w/'final.npy','r+')
mx=np.load(w/'mx.npy')
h=np.load(w/'final_hands.npy')
grids=list(fields(mx))
for i in np.flatnonzero(h.sum(1)>0):
    iv=idsL[h[i]>0]
    opts=unit(np.array([v for v in product([-1,0,1],repeat=3) if sum(np.abs(v))>0]))
    k=np.mean(p[i,iv],0)
    base=p[i].copy()
    for size in (.22,.38,.56,.85,1.25):
        f=norm(p[i]-k);amp=np.exp(-(f/(.30+size*.45))**2)*((side==0)&(weights[:,13:15].sum(1)>.05))
        candidates=(base+amp[None,:,None]*(opts@mx[i,0,:3,:3].T)[:,None,:]*size).astype('f')
        clean=crosscheck(candidates,triR,idsL).sum(1)==0
        for t,g,o,z in grids:
            clean&=report(candidates,side,np.tile(t[i],(len(opts),1,1)),g,o,z)[:,:,0].min(1)>.009
        if clean.any():
            j=np.where(clean)[0][0];p[i]=candidates[j];print('Corrective at',i+1,size,opts[j]);break
p.flush()
# Smoothly open up the framing in the action families with a large lower sweep.
bounds=np.load(w/'bounds.npy')
for e in cuts:
    if e['mode'] not in ('exchange','inspection','gesture'):continue
    ids=getframes(e);lo=bounds[ids,0,1];hi=bounds[ids,1,1]
    amount=np.minimum(np.maximum(-.96-lo,0.),np.maximum(.89-hi,0))
    amount=gaussian_filter1d(amount,4)
    mx[ids,5,:3,:3]=mx[ids,5,:3,:3]@Rotation.from_euler('x',(-.29*amount)[:,None]).as_matrix()
np.save(w/'camera.npy',mx)
run(p,'release')
assess(p,'release',mx)
