from pads9 import *
from relax6 import band,spread_mask
def finish(n):
    s=np.load(work/(n+'S.npz'));p=s['p'];m=s['m'];b=s['bones']
    issues=np.load(work/(n+'S_pairs.npz'))['mask']
    folds=band(spread_mask(((issues&2)>0)&right[None],12,9.),5,1.4)
    for i in np.where(folds.max(1)>.001)[0]:
        v=folds[i,:,None]
        for _ in range(27):p[i]+=.66*v*(W@p[i]-p[i])
    if n=='reload':
        q=np.load(work/'reloadB.npz')
        old=q['p'];mb=q['m'];bb=q['bones']
        # Slide the back edge of the replacement past the folded knuckles.
        for i in range(99,121):
            x,y,z=xform(p[i],inv(m[i,4])).T
            fn=smooth(99.,106.,i)*smooth(121.,114.,i)
            w=np.exp(-((x+.98)/1.17)**2-((y+2.72)/1.38)**2-((z-4.36)/2.95)**2)*right
            p[i]+=np.outer(w*fn,m[i,4,:3,:3]@[-.17,-.36,-.04])
        left=[j for j,k in enumerate(bones) if k.endswith('_l')]
        for i in range(207,225):
            # Finish seating before moving the palm and departing prop outboard.
            d=smooth(216.,224.,i)
            p[i,~right]=old[i,~right]+(p[i,~right]-old[i,~right])*d
            b[i,left,:3,3]=bb[i,left,:3,3]+d*(b[i,left,:3,3]-bb[i,left,:3,3])
            m[i,3,:3,3]=mb[i,3,:3,3]+d*(m[i,3,:3,3]-mb[i,3,:3,3])
        for i in range(213,225):
            x,y,z=xform(p[i],inv(m[i,4])).T
            w=np.exp(-((x-1.26)/1.28)**2-((y-1.8)/1.46)**2-((z-.38)/1.26)**2)*(~right)
            p[i]+=np.outer(w*smooth(213,218,i)*smooth(225,221,i),m[i,4,:3,:3]@[.33,.32,-.09])
        pts=p[207:225];data=m[207:225]
        project(pts,data,.048,(4,3,0),6);envelope(pts,data,(4,3,0),.073)
    np.savez(work/(n+'.npz'),p=p,m=m,bones=b,contact=s['contact'])
for n in sys.argv[1:]:finish(n)
