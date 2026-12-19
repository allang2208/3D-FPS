from polish7 import *
from contacts6 import spread,W
def refine(label,new):
    d=np.load(work/(label+'.npz'));p,m,b,g=d['p'],d['m'],d['bones'],d['contact']
    flags=np.load(work/(label+'_pairs.npz'))['mask']
    same=(flags&2)>0
    def signal(k,group):
        return band(np.any((flags[:,weight(group)>.18]&k)>0,axis=1).astype('f'),7,1.65)
    lower=spread(weight(['pinky_01_l','pinky_02_l','pinky_03_l','pinky_metacarpal_l']),7)
    edge=spread(weight(['index_02_l','index_03_l']),6)
    ring=spread(weight(['ring_01_l','ring_02_l','ring_metacarpal_l']),5)
    middle=spread(weight(['middle_01_l','middle_02_l','middle_metacarpal_l']),5)
    ridge=signal(32,['pinky_metacarpal_l','pinky_01_l','pinky_02_l','middle_01_l','index_01_l'])
    rm=signal(2,['ring_01_l','middle_01_l'])
    carry=signal(1,['ring_03_l','ring_02_l','pinky_03_l'])
    mid=signal(4,['middle_02_r','middle_03_r'])
    active=np.zeros(len(b),bool)
    for i in range(len(p)):
        if ridge[i]>.001:
            x,y,z=xform(p[i],inv(m[i,3])).T
            pos=np.exp(-((x+1.12)/1.44)**2-((y-2.28)/1.14)**2-((z-.23)/1.4)**2)*(~right)
            neg=np.exp(-((x+1.33)/1.41)**2-((y+2.20)/1.35)**2-((z+.6)/1.5)**2)*(~right)
            local=np.outer(pos,[-.40,.62,-.17])+np.outer(neg,[-.57,-.58,-.18])
            local+=np.outer(lower,[.19,.23,-.36])
            p[i]+=ridge[i]*(local@m[i,3,:3,:3].T)
            active[i]=True
        if rm[i]>.001:
            # Separate the two adjacent finger chains along their own knuckle line.
            lateral=unit(b[i,index['ring_01_l'],:3,3]-b[i,index['middle_01_l'],:3,3])
            p[i]+=np.outer(ring-middle,lateral)*rm[i]*.245
            active[i]=True
        if carry[i]>.001:
            x,y,z=xform(p[i],inv(m[i,0])).T
            region=np.exp(-((x+.78)/3.1)**2-((y-38.)/2.5)**2-((z+17.65)/2.65)**2)
            p[i]+=np.outer(region*(~right)*carry[i],m[i,0,:3,:3]@[-.25,1.1,-.52])
            active[i]=True
        if mid[i]>.001:
            x,y,z=xform(p[i],inv(m[i,0])).T
            region=np.exp(-((x+.15)/2.4)**2-((y-40.)/1.8)**2-((z+12.35)/1.7)**2)
            p[i]+=np.outer(region*right*mid[i],m[i,0,:3,:3]@[0.,.04,-.57])
            active[i]=True
    a=band(spread_mask(same,12,7.5),3,1.35)
    for i in np.flatnonzero(a.max(1)>.002):
        k=a[i,:,None]
        for j in range(26):p[i]+=.67*k*(W@p[i]-p[i])
        active[i]=True
    ids=np.flatnonzero(active)
    for j in range(0,len(ids),200):
        sel=ids[j:j+200];x=p[sel]
        project(x,m[sel],.045,(0,1,3),5)
        envelope(x,m[sel],(0,1,3),.068)
        p[sel]=x
    np.savez(work/(new+'.npz'),p=p,m=m,bones=b,contact=g)
    print(new,len(ids),flush=True)
if __name__=='__main__':
    for key in sys.argv[1:]:refine(key+'2',key+'3')
