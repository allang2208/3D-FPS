"""Fit the plane of the roll against the V9 hand. Swept-radius approximation for authoring only."""
from spin import *
def cloud(gun,side,dry):
    w=weapon(gun);j=w.id;s=sign(side)
    opening=16;frames=np.arange(opening,49);b=np.tile(w.grip,(len(frames),1,1,1))
    b[:,w.sides[side]]=w.skeleton(side)
    p=close_chain(w,side,b,np.tile(I,(len(frames),1,1)),frames,dry)
    pp=b[33-opening]
    m=(w.w@(pp@inv(w.rest))[:,:3].reshape(-1,12)).reshape(-1,3,4)
    skin=mv(m[:,:,:3],w.bind)+m[:,:,3]
    sample=[]; rng=np.random.default_rng(512)
    for finger in ['middle','ring','pinky','thumb','hand','index']:
        joints=finger_chain(w,finger,side) if finger!='hand' else [j('hand_'+side)]
        sample.append(skin[rng.choice(np.flatnonzero(w.w[:,joints].sum(1)>.67),240)])
    shape=w.local('idle_empty' if dry else 'idle')[0]
    tr=w.t[w.gunfaces];item=shape@inv(w.rest)
    surf=mv(item[w.owner,:3,:3],w.v)+item[w.owner,:3,3]
    tri=surf[tr]
    areas=norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]))
    q=tri[rng.choice(len(tri),11000,p=areas/areas.sum())]
    A=rng.dirichlet([1,1,1],len(q))
    return (q*A[:,:,None]).sum(1)-p,np.vstack(sample)-p
def fit(k,side,dry):
    surface,skin=cloud(k,side,dry)
    def project(a,v):
        x=a@v;return np.stack([x,np.sqrt(np.maximum(0,(a*a).sum(1)-x*x))],1)
    def cost(yaw,pitch):
        axis=unit(np.array([1,sign(side)*np.tan(np.radians(yaw)),sign(side)*np.tan(np.radians(pitch))]))
        q=project(surface,axis);x=project(skin,axis)
        gap=cKDTree(q).query(x)[0]
        penalty=np.maximum(0,.28-gap).reshape(-1,240).mean(1)
        return penalty*100
    a=[]
    for y in range(8,52,4):
        for t in range(-25,22,5):
            v=cost(y,t)
            score=v@np.array([1,1,1,1,1.1,.35])+.002*(y-(32 if k=='N' else 38))**2+.004*(t+6)**2
            a.append((round(float(score),2),y,t,v.round(1)))
    print(k,side,'empty' if dry else 'live',sorted(a)[:2],flush=True)
if __name__=='__main__':
    for k in 'ND':
        for dry in (False,True):
            fit(k,'r',dry)
