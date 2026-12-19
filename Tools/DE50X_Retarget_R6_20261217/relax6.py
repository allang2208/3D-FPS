from collision import *
from scipy.ndimage import maximum_filter1d
def band(x,n=3,std=1.4):
    return gaussian_filter1d(maximum_filter1d(x,n,axis=0),std,axis=0)
def spread_mask(hits,n,amplitude):
    sel=np.where(hits.any(1))[0];out=np.zeros(hits.shape,'f')
    for i in sel:
        a=hits[i].astype('f')
        for _ in range(n):a+=.66*(W@a-a)
        out[i]=np.clip(a*amplitude,0,1)
    return out
def correct_fold(p,flags,factor=1.):
    # Keep the dynamic corrective strictly local to non-neighbouring self intersections.
    near=band(spread_mask(flags,7,4.5),3,1.15)
    for i in np.where(near.max(1)>.001)[0]:
        q=p[i]
        start=q.copy()
        mask=np.clip(near[i]*factor,0.,1.)[:,None]
        for _ in range(21):
            q+=mask*(.69*(W@q-q))
        # Compensate local shrinkage near the crease.
        q+=mask*.035*(start-q)
def apply(label,new,first=True):
    d=np.load(work/(label+'.npz'));p=d['p'];m=d['m'];b=d['bones']
    test=np.load(work/(label+'_pairs.npz'));flags=test['mask']
    cross=(flags&1)>0;selfhit=(flags&2)>0
    def move(pose,delta):p[:]+=delta.astype('f')
    # Divide soft tissue separation between the two hands, taking direction
    # from the calibrated body frame and contact membership, not clip time.
    def has(flag,channel):
        return band(np.any(flag[:,wts[:,[index[x] for x in channel]].sum(1)>.22],axis=1).astype('f'),5,1.7)
    def local_adjust(j,ix,field):
        for i in np.where(ix>.0004)[0]:
            u=xform(p[i],inv(m[i,j]))
            q=field(u,ix[i],i)
            p[i]+=q@m[i,j,:3,:3].T
    def heel(u,v,t):
        x,y,z=u.T
        w=np.exp(-((x+3.25)/2.45)**2-((y-36)/2.6)**2-((z+14.55)/4.75)**2)*(~right)
        return np.outer(w*v,[-.94,.09,0.])
    def separate(u,v,i):
        x,y,z=u.T
        # Resolve conflicting glove/skin volumes in the source dual-object grip.
        w=weight(['pinky_01_r','pinky_02_r','pinky_metacarpal_r'])+.42*weight(['pinky_03_r','ring_01_r','ring_metacarpal_r'])
        w+=.17*weight(['hand_r','ring_02_r'])
        w=spread(w,7)*smooth(29.,32.,y)*smooth(39.2,36.4,y)
        opposite=spread(weight(['index_01_l','index_02_l','index_03_l','middle_03_l']),6)
        opposite*=smooth(-23.,-19.8,z)*smooth(39.,37.,y)
        return (np.outer(w,[.44,-.69,.92])+np.outer(opposite,[-.33,.06,-1.33]))*v
    def ridge(u,v,f):
        x,y,z=u.T
        mask=np.exp(-((x-.29)/1.86)**2-((y-2.18)/1.0)**2-((z-.17)/1.28)**2)*(~right)
        return np.outer(mask*v,[.12,.83,-.22])
    def press(u,v,i):
        x,y,z=u.T
        w=np.exp(-((x+1.6)/1.15)**2-((y-31.7)/1.32)**2-((z+13.0)/1.88)**2)*right
        w2=np.exp(-((x-.4)/1.92)**2-((y-40.2)/2.45)**2-((z+12.68)/1.53)**2)*right
        w3=np.exp(-((x-.6)/1.3)**2-((y-35.4)/2.8)**2-((z+20.38)/.72)**2)*(~right)
        return (np.outer(w,[-.24,0.,0.])+np.outer(w2,[0,.02,-.52])+np.outer(w3,[0,0,-.28]))*v
    local_adjust(0,has(cross,['thumb_01_l','thumb_02_l','hand_l']),heel)
    local_adjust(0,has(cross,['index_02_l','index_03_l']),separate)
    local_adjust(0,band(np.any(flags&4,axis=1).astype('f')),press)
    for j in (3,4):
        local_adjust(j,band(np.any(flags&(1<<(j+2)),axis=1).astype('f')),ridge)
    correct_fold(p,selfhit)
    # Smoothing the surface in the moving reference space keeps the
    # original actor and camera transforms bit-identical.
    solve(p,m)
    save(new,p,m,b)
    print('correction',new,flush=True)
if __name__=='__main__':apply('pressure','solve')
