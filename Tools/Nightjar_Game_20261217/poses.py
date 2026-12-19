from recipe import *
basis=np.load(job/'Basis.npz')
extra=['N9_MagazineB','N9_GripSafety','N9_DisplayRound','N9_RoundB','N9_FollowerB']
names.extend(extra);parents.extend(['WPN_root']*len(extra))
rest=np.concatenate([rig,np.tile(np.eye(4),(len(extra),1,1))])
idx={k:i for i,k in enumerate(names)}
pivots={'WPN_Slide':[0,-1.8,3.0],'WPN_Barrel':[0,2.,2.2],'WPN_Hammer':[0,-4.754,.965],'WPN_Safety':[-.66,-4.93,.3],
 'WPN_Trigger':[0,1.2,-1.53],'N9_GripSafety':[0,-5.37,.27],'WPN_SlideRelease':[-.66,3.56,.78],'WPN_MagRelease':[-.66,.28,-2.29],
 'WPN_SOCKET_Magazine':[0.,-2.976,-3.672],'N9_MagazineB':[0.,-2.976,-3.672],'N9_DisplayRound':[0,-1.69,1.35]}
for k in names:
    if k.startswith('WPN_') or k in extra:
        j=idx[k];parents[j]='VM_Root' if k=='WPN_root' else 'WPN_root'
        point=np.array(pivots.get(k,[0,0,0]))*model_scale
        rest[j]=mat(p=D[:3,:3]@point)
for k,pt in dict(WPN_RearSight=[0,-3.5,4.34],WPN_FrontSight=[0,14.,4.34],WPN_SOCKET_Eject=[1.1,1.6,3.6],WPN_SOCKET_Muzzle=[0,15.59,2.9]).items():
    rest[idx[k]]=mat(p=D[:3,:3]@pt)
    parents[idx[k]]='WPN_Barrel' if 'Muzzle' in k else 'WPN_Slide'
parentidx=np.array([idx[k] if k else -1 for k in parents])
R=inv(rest[parentidx])@rest;R[0]=rest[0]
def pose(n,dry=False):
    m,b,flags=sample(n)
    eye=frame_camera(m);group=eye[:,None]@m
    p=np.tile(rest,(len(b),1,1,1))
    p[:,armidx]=eye[:,None]@b@convert@rig[armidx]
    if dry:
        h=take('idle_empty')['actors'][0]
        for j in (1,2,3,7):group[:,j]=group[:,0]@inv(h[0])@h[j]
        flags[:,0]=True
    for k,j in idx.items():
        if k.startswith('WPN_') or k in extra:
            actor=k
            if k in ('WPN_FrontSight','WPN_RearSight','WPN_SOCKET_Eject','WPN_bolt'):actor='WPN_Slide'
            if k=='WPN_SOCKET_Muzzle':actor='WPN_Barrel'
            if k in ('WPN_Bullet','WPN_Follower'):actor='WPN_SOCKET_Magazine'
            if k in ('N9_RoundB','N9_FollowerB'):actor='N9_MagazineB'
            a=part_names.index(actor) if actor in part_names else 0
            pp=group[:,a].copy()
            if 'Follower' in k:pp=pp@mat(p=flags[:,int(a==10),None]*np.array([0.,1.825,8.34])*model_scale)
            p[:,j]=pp@D@rest[j]
    scales=np.ones((len(b),len(names)),'f')
    for k,hide in [('N9_DisplayRound',flags[:,0]&(norm(m[:,11,:3,3]-m[:,0,:3,3])<7)),('WPN_Bullet',flags[:,0]),('N9_RoundB',flags[:,1])]:
        scales[hide,idx[k]]=.00001
    return p,basis[n],scales
def pack(side,label,p,c,fps,scales=None):
    folder=job/side;folder.mkdir(exist_ok=True)
    rel=inv(p[:,parentidx])@p
    rel[:,0]=p[:,0]
    motion=inv(R)@rel
    loc=motion[:,:,:3,3]*.01
    q=Rotation.from_matrix(motion[:,:,:3,:3].reshape(-1,3,3)).as_quat().reshape(len(p),len(names),4)[:,:,[3,0,1,2]]
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1)<0,-1.,1.),axis=0)[:,:,None]
    if scales is None:scales=np.ones((len(p),len(names)),'f')
    np.savez(folder/(label+'.npz'),channels=np.concatenate([loc,q],axis=-1).astype('f'),fps=fps,weights=c,scales=scales)

def single():
    for label,n in roles.items():
        for dry in ([False,True] if label in ['sprint','quickcombat','aim'] else [False]):
            p,c,scales=pose(n,dry)
            pack('Single',label+('_empty' if dry else ''),p,c,60//stride(n),scales)
def dual(side):
    d=np.load(donors/(side+'.npz'))
    wp=idx['WPN_root']
    for k in (['equip'] if '--equip-only' in sys.argv else ['idle','idle_empty','fire','fire_last','equip','reload','reload_empty','quickcombat','quickcombat_empty','quickcombat_left','quickcombat_left_empty','sprint','sprint_empty']):
        raw=d[k].copy();raw[:,:,:3,3]*=100
        p=np.tile(rest,(len(raw),1,1,1));p[:,:wp]=raw[:,:wp]
        # Match the existing pistol's trigger reference rather than its muzzle length.
        dr=d['idle'][0,wp].copy();dr[:3,3]*=100
        G=raw[:,wp]@mat(p=[0,.073,.11])
        for name,j in idx.items():
            if not (name.startswith('WPN_') or name=='N9_MagazineB'):continue
            a='WPN_Slide' if name in ('WPN_Slide','WPN_RearSight','WPN_SOCKET_Eject','WPN_FrontSight','WPN_bolt') else name
            p[:,j]=G@rest[j]
            if a in ['WPN_Slide','WPN_SOCKET_Magazine','WPN_Hammer','WPN_SlideRelease','WPN_Trigger']:
                initial=d['idle'][0,idx[a]].copy();initial[:3,3]*=100
                pp=raw[:,idx[a]]@inv(initial)@dr@mat(p=[0,.073,.11])@rest[j]
                p[:,j]=pp
        for tag in ('WPN_Follower','WPN_Bullet'):
            p[:,idx[tag]]=p[:,idx['WPN_SOCKET_Magazine']]@inv(rest[idx['WPN_SOCKET_Magazine']])@rest[idx[tag]]
        p[:,idx['N9_GripSafety']]=G@rest[idx['N9_GripSafety']]
        if '--equip-only' not in sys.argv:pack(side,k,p,np.empty((len(p),0)),60)
        if k=='equip':
            # Carry the locked slide relative to the moving draw root, including rear sight and port.
            dry=d['idle_empty'][0].copy();dry[:,:3,3]*=100
            for bone in ('WPN_Slide','WPN_RearSight','WPN_SOCKET_Eject','WPN_FrontSight','WPN_bolt','WPN_SlideRelease','WPN_Hammer'):
                key=bone if bone in ('WPN_SlideRelease','WPN_Hammer') else 'WPN_Slide'
                initial=d['idle'][0,idx[key]].copy();initial[:3,3]*=100
                p[:,idx[bone]]=raw[:,wp]@inv(dry[wp])@dry[idx[key]]@inv(initial)@dr@mat(p=[0,.073,.11])@rest[idx[bone]]
            pack(side,'equip_empty',p,np.empty((len(p),0)),60)

if __name__=='__main__':
    single()
    dual('r');dual('l')
    np.savez(job/'rig.npz',names=names,parents=parents,rest=rest)
    print('Manny channels completed')
