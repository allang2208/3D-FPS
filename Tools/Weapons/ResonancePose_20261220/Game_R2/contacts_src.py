from kin import *
from scipy.spatial.transform import Rotation
maps=json.loads((batch/'routes.json').read_text())
def group(n):
    if n in ('akm_1','svch_0'):return n
    if n.startswith(('m16a2_','ash12_')):return n.split('_')[0]+'_0'
    return plan[n]['grip']
def full(n):
    key=group(n)
    file=tmp/(key+'_smooth.npy')
    return np.load(file if file.exists() else tmp/(key+'_route.npy'))
for n,m in plan.items():
    R,t=grip_frame(n)
    poses=full(n)
    self_pose=pose(old/n/'now.pose')
    frame=X(self_pose[m['bone'].lower()]);inv=np.linalg.inv(frame)
    world=np.stack([put(P,R,t) for P in poses])
    localgrip=inv@world
    height=frame[:3,3]
    a=dict(slot=n,frame=m['bone'],source=maps[n],space='unscaled attachment bone / UE cm, XYZW',samples=[])
    for k,H in enumerate(localgrip):
        L=local(H)
        Q=Rotation.from_matrix(L[:,:3,:3]).as_quat()
        if k:
            flip=(Q*last).sum(1)<0;Q[flip]*=-1.
        last=Q
        a['samples'].append(dict(location=(L[0,:3,3]*.1).round(7).tolist(),rotation={b:Q[i].round(8).tolist() for i,b in enumerate(names)}))
    p=batch/'Source/Contacts';p.mkdir(exist_ok=True)
    save(p/(n+'.json'),a)
    np.savez_compressed(p/(n+'.npz'),frames=world,joints=names,parent=parent,station=R,offset=t)
print('Contact records',len(plan))
