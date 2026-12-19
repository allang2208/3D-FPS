from pads9 import *
from relax6 import band,spread_mask
def settle(n):
    a=np.load(work/(n+'.npz'));r=np.load(work/(n+'_pairs.npz'))
    p,m,b=a['p'],a['m'],a['bones']
    h=r['hits'];flag=r['mask']
    sel=(flag&2)>0
    fold=band(spread_mask(sel,14,10.),5,1.38)
    # Pulled web between the first two fingers. Resolve across the gap rather than just shrinking the joint.
    wa=weight(['index_01_l','index_02_l','index_03_l','index_metacarpal_l'])
    wb=weight(['middle_01_l','middle_02_l','middle_03_l','middle_metacarpal_l'])
    for i in range(225,290):
        v=unit(b[i,index['index_01_l'],:3,3]-b[i,index['middle_01_l'],:3,3])
        fac=smooth(225,244,i)*smooth(289,276,i)
        p[i]+=np.outer(wa-wb,v)*fac*.165
    for i in np.where(fold.max(1)>.001)[0]:
        v=fold[i,:,None]
        for _ in range(40):p[i]+=.67*v*(W@p[i]-p[i])
    ids=np.where(fold.max(1)>.001)[0]
    q=p[ids];project(q,m[ids],.047,(0,1,2,1),6);envelope(q,m[ids],(0,1,2),.078);p[ids]=q
    np.savez(work/'emptyC.npz',p=p,m=m,bones=b,contact=a['contact'])
settle('emptyB')
