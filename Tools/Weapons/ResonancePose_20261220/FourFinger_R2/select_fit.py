from core import *
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from hollow import body,ease
for n in NAMES:
    g,t,delta=body(n)
    z=np.load(w/f'{n}_T274.npz');T=z['T']
    q=np.load(w/f'grip_{n}_274.npz')
    f=q['f'];v=q['p']
    original3=np.load(before/f'grip_{n}_1.npz')['p']
    if np.linalg.norm(v[g[:,2]>delta[2]-4.]-g[g[:,2]>delta[2]-4.],axis=1).max()>.00001:raise RuntimeError('Crown moved')
    data=np.load(before/(n+'_map.npz'));r=data['r'];a=data['t']
    native=np.load(before/(n+'_fbx.npy'))
    dist,i=cKDTree(g).query(native@r+a)
    if max(dist)>.0006:raise ValueError(n)
    offset=(v-g)[i]
    np.savez(w/f'grip_{n}_2.npz',p=v,f=f,original=g,delta=offset,r=r,t=a)
    baseline=np.load(before/f'{n}_R1.npz')['T']
    np.savez(w/f'{n}_R2.npz',T=T,x=z['x'],sc=2,gloves=z['gloves'],skin=z['skin'])
    sk=Hand(n)
    parent=[-1]+[0 if 'metacarpal' in k or k=='thumb_01_l' else j-1 for j,k in enumerate(names) if j>0]
    def qmat(A):return dict(position_mm=A[:3,3].tolist(),xyzw=Rotation.from_matrix(A[:3,:3]).as_quat().tolist())
    raw0=pose(work/n/'now.pose')
    joints={};target={}
    for j,(k,b) in enumerate(zip(names,parent)):
        M=T[j] if b<0 else np.linalg.inv(T[b])@T[j]
        N=baseline[j] if b<0 else np.linalg.inv(baseline[b])@baseline[j]
        joints[k]=dict(frame=names[b] if b>=0 else 'WPN_root',target=qmat(M),reference=qmat(N))
        target[k]=qmat(T[j])
    summary=dict(model=n,asset=(work/n/'done.txt').read_text('utf8').splitlines()[1],space='UE WPN_root without scale, mm. Quaternion xyzw.',hand=joints,absolute=target,
      wrist_delta_mm=float(np.linalg.norm(T[0,:3,3]-baseline[0,:3,3])),wrist_rotation_deg=float(np.degrees(Rotation.from_matrix(T[0,:3,:3]@baseline[0,:3,:3].T).magnitude())),drop_mm=float(original3[:,2].min()-v[:,2].min()),max_change_from_three_mm=float(np.max(np.linalg.norm(v-original3,axis=1))),
      length_error_mm=max(abs(np.linalg.norm(np.array(u['target']['position_mm']))-np.linalg.norm(np.array(u['reference']['position_mm']))) for u in list(joints.values())[1:]),status='offline contact study only')
    (source/(n+'_pose.json')).write_text(json.dumps(summary,indent=2),encoding='utf8')
    np.savez_compressed(source/(n+'_native.npz'),original=native,offset=offset@r.T,transform=r,translation=a,T=T,offset3=(original3-g)[i]@r.T,base=baseline,parameters=z['x'])
    print(n,'wrist',summary['wrist_delta_mm'],summary['wrist_rotation_deg'],'err',summary['length_error_mm'],flush=True)
