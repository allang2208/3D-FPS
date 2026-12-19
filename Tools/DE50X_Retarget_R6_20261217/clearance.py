from relax6 import *
def smoothstep(x):return smooth(0.,1.,x)
def fit(name,new):
    d=np.load(work/(name+'.npz'));p,m,b=d['p'],d['m'],d['bones']
    flags=np.load(work/(name+'_pairs.npz'))['mask']
    hits=np.load(work/(name+'_pairs.npz'))['hits']
    def hit(mask,names):
        return np.any(mask[:,weight(names)>.2],axis=1)
    def delta(j,values,fn):
        for i in np.where(values>.001)[0]:
            q=xform(p[i],inv(m[i,j]))
            p[i]+=fn(q.T,i)@m[i,j,:3,:3].T*values[i]
    def opening(u,i):
        x,y,z=u
        pad=smooth(26.,32.,y)*(~right)
        a=smooth(40.,35.,y);tip=smooth(-4.,-1.,x)
        return pad[:,None]*np.column_stack([-1.47*a-.12,.39+.82*tip,-.36-.55*tip])
    def boundary(u,i):
        x,y,z=u;pad=spread(weight(['middle_01_l','middle_02_l','middle_03_l']),4)
        start=pad*smooth(31.,37.,y)
        i0=spread(weight(['pinky_02_r','pinky_03_r']),5)
        return np.outer(start,[.1,1.52,-1.22])+np.outer(i0,[.34,-.31,.24])
    def local(u,i):
        x,y,z=u
        left=(~right)
        mask=np.exp(-((x-.04)/2.7)**2-((y-2.4)/1.1)**2-((z-.14)/1.6)**2)*left
        return np.outer(mask,[-.018,1.28,-.14])
    def unpinch(u,i):
        x,y,z=u
        k=weight(['ring_01_l','ring_02_l','ring_03_l'])+.72*weight(['pinky_01_l','pinky_02_l','pinky_03_l'])
        k=spread(k,4)
        return np.outer(k,[.44,-.15,-.91])
    same=(flags&2)>0;cross=(flags&1)>0
    open0=hit(cross,['thumb_01_l','pinky_metacarpal_l','ring_metacarpal_l','hand_l'])
    a=band(open0.astype('f'),1,.85)
    # Maintain sewn attachment of the bind support where the initial pose has no overlap.
    a[0]=a[-1]=0.
    delta(0,a,opening)
    delta(0,band((hit(cross,['middle_03_l'])&~open0).astype('f'),3,.91),boundary)
    ring=hit(same,['ring_02_l','ring_03_l','middle_03_l'])
    delta(0,band(ring.astype('f'),5,2.),unpinch)
    for j in (3,4):
        delta(j,band(np.any(flags&(1<<(j+2)),axis=1).astype('f'),5,1.27),local)
    correct_fold(p,same)
    project(p,m,.064,(0,3,4),6)
    envelope(p,m,(0,3,4,0),.094)
    save(new,p,m,b)
if __name__=='__main__':fit('solve','fixed')
