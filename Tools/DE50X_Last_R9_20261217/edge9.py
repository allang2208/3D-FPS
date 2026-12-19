from pads9 import *
from depth import crosscheck,triR,idsL,depth
import shutil
for n,center,digit in [('empty',180,'middle'),('reload',217,'ring')]:
    path=work/(n+'.npz')
    cache=work/(n+'Loose.npz')
    if not cache.exists():shutil.copyfile(path,cache)
    a=np.load(cache);p=a['p'];m=a['m'];b=a['bones']
    ids=np.arange(center-6,center+7)
    sel=weight([digit+'_03_l'])+.42*weight([digit+'_02_l'])
    if n=='reload':sel+=weight(['pinky_03_l'])+.62*weight(['pinky_02_l'])
    pad=spread(sel,4)
    for i in ids:
        g=np.exp(-.5*((i-(center-.3))/2.13)**2)
        shift=(m[i,0,:3,:3]@np.array([0.,.28,-.46] if n=='empty' else [0.,.23,-.28]))*g
        p[i]+=np.outer(pad,shift)
    pts=p[ids].copy();project(pts,m[ids],.04,(3,4,0),4);envelope(pts,m[ids],(0,3,4),.061);p[ids]=pts
    if n=='reload':
        from relax6 import spread_mask,band
        defects=np.load(work/'edge_mask.npz')['mask']
        local=band(spread_mask((defects[ids]&2)>0,9,8.),3,1.05)
        for k,i in enumerate(ids):
            for _ in range(17):p[i]+=.58*local[k,:,None]*(W@p[i]-p[i])
    z=depth(p,triR,idsL,ids,crosscheck(p[ids],triR,idsL))
    print(n,(z[:,0]*10).round(2))
    np.savez(path,p=p,m=m,bones=b,contact=a['contact'])
