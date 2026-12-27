from render import *
def at(motion,i):
    m=poses[motion][i]
    t=halberd(m)
    if motion in ('Death','DeathDown') and i>=(20 if motion=='Death' else 97):
        t=drop[motion][i]
    return np.concatenate((m@ibind,(t@invweapon)[None]))
drop={k:np.load(work/(k+'_weapon.npy')) for k in ('Death','DeathDown')}

def interpolate(a,b,alpha):
    A=Rotation.from_matrix(a[:,:3,:3]);B=Rotation.from_matrix(b[:,:3,:3])
    q=(A*Rotation.from_rotvec((A.inv()*B).as_rotvec()*alpha)).as_matrix()
    return q,a[:,:3,3]*(1-alpha)+b[:,:3,3]*alpha
def local(M):
    frames=np.linalg.inv(M[parents])@M
    frames[0]=M[0]
    return frames
def motion(ground=False):
    frames=[]
    for idx in range(27):
        frames.append(at('Idle',idx))
    if ground:
        for f in range(125):
            frames.append(at('Knockdown',min(f,110)))
    prior=local(poses['Knockdown'][110] if ground else poses['Idle'][26])
    key='DeathDown' if ground else 'Death'
    base=72 if ground else 0
    for i in range(base,145):
        t=(i-base)/(.14*60 if ground else .115*60)
        if t<1.:
            r,p=interpolate(prior,local(poses[key][i]),t*t*(3-2*t))
            mat=np.tile(np.eye(4),(len(names),1,1));mat[:,:3,:3]=r;mat[:,:3,3]=p
            dst=fk(mat)
            frames.append(np.concatenate((dst@ibind,(halberd(dst)@invweapon)[None])))
        else:frames.append(at(key,i))
    frames.extend([frames[-1]]*34)
    return frames

def corners(seq):
    # Use deformed samples to compose a single locked camera.
    pts=[]
    ids0=np.arange(len(verts))
    subs=ids0[::29]
    frame_verts=verts[subs]
    bi=bid[subs]; wei=weights8[subs]
    for m in seq:
        vv=np.zeros_like(frame_verts)
        for i in range(bi.shape[1]):
            a=m[bi[:,i]]
            vv+=wei[:,i,None]*((a[:,:3,:3]@frame_verts[:,:,None])[:,:,0]+a[:,:3,3])
        pts.append(vv)
    return np.array(pts)
def fit(bounds,az,el,d=595.,pad=.865):
    a=math.radians(az);b=math.radians(el)
    pos=V(math.cos(a)*math.cos(b),math.sin(a)*math.cos(b),math.sin(b))*d
    basis=cam(pos,V(0,0,0))[:3,:3];center=V(2,3,70)
    for _ in range(5):
        x=(bounds.reshape(-1,3)-center)@basis.T
        q=x[:,:2]/(d-x[:,2,None]);lo=q.min(0);hi=q.max(0)
        center+=basis.T@np.r_[.5*(hi+lo)*d,0.]
    fov=math.degrees(2*math.atan(max((hi-lo)*np.array([1/aspect,1])*.5)/pad))
    camera(az,el,d,fov,tuple(center))
    return [az,el,d,float(fov),center.tolist()]
if __name__=='__main__':
    take=motion()
    pts=corners(take)
    rows=[]
    for a,b in [(143,42),(157,36),(203,38),(19,63),(22,31),(66,48)]:
        print(fit(pts,a,b))
        imgs=[render(take[i]) for i in (0,48,63,82,163)]
        rows.append(np.hstack([cv2.resize(im,(303,208),interpolation=cv2.INTER_AREA)for im in imgs]))
        if a==143:
            cv2.imwrite(str(work/'pose.jpg'),imgs[-1],[cv2.IMWRITE_JPEG_QUALITY,96])
    cv2.imwrite(str(work/'cameras.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,96])
