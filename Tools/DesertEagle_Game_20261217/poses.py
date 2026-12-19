"""Generate the single/paired FBX pose channels. Driver transforms are full affine pivots; no socket retiming."""
from recipe import *
from scipy.spatial.transform import Slerp
from scipy.ndimage import gaussian_filter1d
basis=np.load(job/'Basis.npz')
names.append('DE_MagazineB');parents.append('WPN_root')
rig=np.concatenate([rig,rig[:1]])
idx={k:i for i,k in enumerate(names)}
rest=rig.copy()
def setbone(key,pt,parent):
    rest[idx[key]]=mat(p=(origin-np.asarray(pt))*[1.,1.,-1.])
    parents[idx[key]]=parent
setbone('WPN_root',origin,'VM_Root')
for k in names:
    if k.startswith('WPN_') and k!='WPN_root':setbone(k,origin,'WPN_root')
for k,pt,parent in [('WPN_Slide',[-.11,36.,-5.2],'WPN_root'),('WPN_RearSight',[-.11,33.28,-2.68],'WPN_Slide'),
    ('WPN_FrontSight',[-.11,56.32,-2.67],'WPN_Barrel'),('WPN_Barrel',[-.11,46.,-5.45],'WPN_root'),
    ('WPN_SOCKET_Muzzle',[-.11,57.52,-5.45],'WPN_Barrel'),('WPN_SOCKET_Eject',[1.12,42.,-5.15],'WPN_Slide'),
    ('WPN_SOCKET_Magazine',slot[:3,3],'WPN_root'),('DE_MagazineB',slot[:3,3],'WPN_root'),
    ('WPN_Trigger',[-.11,40.42,-8.83],'WPN_root'),('WPN_SlideRelease',catch['pivot'],'WPN_root'),
    ('WPN_Hammer',[-.11,31,-6.45],'WPN_root'),('WPN_Safety',[-.1,33.4,-5.1],'WPN_Slide'),
    ('WPN_MagRelease',[-.11,38.2,-11.67],'WPN_root')]:setbone(k,pt,parent)
pivot=mat(D[:3,:3],origin)
R=np.zeros((len(names),4,4))
for j in range(len(names)):
    R[j]=inv(rest[idx[parents[j]]])@rest[j] if parents[j] else rest[j]
parentidx=np.array([idx[k] if k else -1 for k in parents])
# Empty states retain the raised catch, including when firing is interrupted.
held=take('empty')['m'][0]
locked=inv(held[0])@held[1]
def child(p,k):
    j=idx[k];return p[:,parentidx[j]]@R[j]
def pose(n,empty=False):
    m,b,_=sample(n)
    count=len(m);eye=frame_camera(m);group=eye[:,None]@m
    p=np.tile(rest,(count,1,1,1))
    p[:,armidx]=eye[:,None]@b@chain@rig[armidx]
    root=group[:,0]@pivot
    lifted,pressed=get_steps(n,count)
    if empty:
        lifted=np.ones(count)
        group[:,1]=group[:,0]@locked
    for k in names:
        if k.startswith('WPN_') or k=='DE_MagazineB':
            j=idx[k]
            pp=group[:,1 if k in ('WPN_Slide','WPN_RearSight','WPN_SOCKET_Eject','WPN_Safety','WPN_bolt') else 2 if k=='WPN_Hammer' else 0]@pivot
            if k=='WPN_SOCKET_Magazine' or k=='DE_MagazineB':
                mag=3 if k=='WPN_SOCKET_Magazine' else 4
                pp=group[:,mag]@inv(slot)@pivot
            p[:,j]=pp@rest[j]
    p[:,idx['WPN_SlideRelease'],:3,:3]=root[:,:3,:3]@Rotation.from_euler('x',.153*lifted[:,None]).as_matrix()
    p[:,idx['WPN_Trigger'],:3,:3]=root[:,:3,:3]@Rotation.from_euler('x',np.radians(10.59)*pressed[:,None]).as_matrix()
    c=basis[n]
    return p, np.repeat(c,count,0) if n=='idle' else c
def donor(n,base,dual=None):
    # Existing sprint/strike actions contribute only their actor path to the R12 grip.
    raw=arm[n].copy() if dual is None else dual[n].copy()
    raw[:,:,:3,3]*=100
    j=idx['WPN_root'];refpose=arm['idle'][0,j].copy() if dual is None else dual['idle'][0,j].copy()
    refpose[:3,3]*=100
    rel=raw[:,j]@inv(refpose)
    p=np.tile(base[0],(len(raw),1,1,1))
    targets=[idx[k] for k in names if k.startswith('WPN_') or k=='DE_MagazineB' or k in bones]
    p[:,targets]=rel[:,None]@p[:,targets]
    return p,np.zeros((len(p),64),'f')
def pack(side,label,p,c,fps):
    folder=job/side;folder.mkdir(exist_ok=True)
    rel=inv(p[:,parentidx])@p
    rel[:,0]=p[:,0]
    motion=inv(R)@rel
    loc=motion[:,:,:3,3]*.01
    q=Rotation.from_matrix(motion[:,:,:3,:3].reshape(-1,3,3)).as_quat().reshape(len(p),len(names),4)[:,:,[3,0,1,2]]
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1)<0,-1.,1.),axis=0)[:,:,None]
    np.savez(folder/(label+'.npz'),channels=np.concatenate([loc,q],axis=-1).astype('f'),fps=fps,weights=c)
def single():
    for n,label in names_map.items():
        p,c=pose(n)
        rate=30 if n=='idle' else 60
        pack('Single',label,p,c,rate)
        if n in ['idle','equip','inspect']:
            pp,cc=pose(n,True);pack('Single',label+'_empty',pp,cc,rate)
    for n in ['sprint','quickcombat']:
        for dry in [False,True]:
            p,c=donor(n,pose('idle',dry)[0]);pack('Single',n+('_empty' if dry else ''),p,c,60)
def dual(side):
    d=np.load(job/(side+'.npz'))
    wp=idx['WPN_root']
    for k in (['equip'] if '--equip-only' in sys.argv else ['idle','idle_empty','fire','fire_last','equip','reload','reload_empty','quickcombat','quickcombat_empty','quickcombat_left','quickcombat_left_empty','sprint','sprint_empty']):
        raw=d[k].copy();raw[:,:,:3,3]*=100
        p=np.tile(rest,(len(raw),1,1,1));p[:,:wp]=raw[:,:wp]
        # Match the existing pistol's trigger reference rather than its muzzle length.
        dr=d['idle'][0,wp].copy();dr[:3,3]*=100
        G=raw[:,wp]@mat(p=[0,.35,-1.87])
        for name,j in idx.items():
            if not (name.startswith('WPN_') or name=='DE_MagazineB'):continue
            a='WPN_Slide' if name in ('WPN_Slide','WPN_RearSight','WPN_SOCKET_Eject','WPN_Safety') else name
            p[:,j]=G@rest[j]
            if a in ['WPN_Slide','WPN_SOCKET_Magazine','WPN_Hammer','WPN_SlideRelease','WPN_Trigger']:
                initial=d['idle'][0,idx[a]].copy();initial[:3,3]*=100
                pp=raw[:,idx[a]]@inv(initial)@dr@mat(p=[0,.35,-1.87])@rest[j]
                p[:,j]=pp
        if '--equip-only' not in sys.argv:pack(side,k,p,np.empty((len(p),0)),60)
        if k=='equip':
            # Carry the locked slide relative to the moving draw root, including rear sight and port.
            dry=d['idle_empty'][0].copy();dry[:,:3,3]*=100
            for bone in ('WPN_Slide','WPN_RearSight','WPN_SOCKET_Eject','WPN_Safety','WPN_SlideRelease','WPN_Hammer'):
                key=bone if bone in ('WPN_SlideRelease','WPN_Hammer') else 'WPN_Slide'
                initial=d['idle'][0,idx[key]].copy();initial[:3,3]*=100
                p[:,idx[bone]]=raw[:,wp]@inv(dry[wp])@dry[idx[key]]@inv(initial)@dr@mat(p=[0,.35,-1.87])@rest[idx[bone]]
            pack(side,'equip_empty',p,np.empty((len(p),0)),60)
if __name__=='__main__':
    if '--equip-only' not in sys.argv:single()
    dual('r');dual('l')
    np.savez(job/'rig.npz',names=names,parents=parents,rest=rest)
    print('Runtime motion written')
