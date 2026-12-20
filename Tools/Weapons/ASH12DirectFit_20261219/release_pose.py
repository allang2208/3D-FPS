"""Author the OT bare wrist and finger block from the existing Oden local rest chain."""
from bare_pose import *
from scipy.spatial.transform import Slerp
held=change(ot,np.array(json.loads((work/'tight0.json').read_text())['x']))
params=readpeel('OT','base')
if (work/'new_open.json').exists():params=np.array(json.loads((work/'new_open.json').read_text()))
released=opened(held,params)
g,idx=rig('OT','idle')
rel=m.inv(g[0,idx['WPN_root']])@rail(g[:1],idx)[0]
def convert(p):return rel@p@m.mat(R_CONV_T)@F_FLIP
def fmt(v):return ', '.join(f'{a:.9f}f' for a in v)
def quat(M):
    q=R.from_matrix(M[:3,:3]).as_quat()
    return 'FQuat('+fmt(q if q[3]>=0 else -q)+')'
def contact():
    # Preserve the weapon-relative animation departure cue and release speed.
    before=(batch/'Before/ASH12SupportContacts.inl').read_text('utf-8-sig')
    lines=before.splitlines()[4:6]
    for block in [convert(held),convert(released)]:
        lines+=['            { FVector('+fmt(block[H,:3,3])+'), '+quat(block[H])+', {']
        for j in F:
            lines+=['                '+quat(m.inv(block[m.bind_parents[j]])@block[j])+', // '+m.bones[j]]
        lines+=['            } },']
    lines+=['        },']
    return '\n'.join(lines)+'\n'
def pass_frame(t):
    h=np.stack([held,released]);p=held.copy()
    for j in [H]+F:
        parent=m.bind_parents[j];mat=h[:,j] if j==H else np.linalg.inv(h[:,parent])@h[:,j]
        L=mat[0].copy()
        L[:3,:3]=Slerp([0.,1.],R.from_matrix(mat[:,:3,:3]))(t).as_matrix()
        if j==H:
            L[:3,3]=mat[0,:3,3]*(1-t)+mat[1,:3,3]*t
            p[H]=L
        else:p[j]=p[parent]@L
    return p
if __name__=='__main__':
    (out/'OT_base.inl').write_text(contact(),encoding='utf-8')
    print('fps',np.load(OUT/'Tracks/OT/idle.npz')['fps'],'wrist delta mm',world_space(held[H,:3,3])-world_space(held0[H,:3,3]),'bone lengths unchanged')
    for k in ['skin','gloves']:
        a,l,f,_=terms(k)
        p=np.stack([world_space(skinv(a,l,pass_frame(t))) for t in np.linspace(0.,1.,15)])
        np.savez(work/(k+'_release.npz'),p=p,f=f)
    (out/'pose.json').write_text(json.dumps(dict(held=json.loads((work/'tight0.json').read_text())['x'],unfold=params.tolist(),wrist_shift_mm=((held[H,:3,3]-held0[H,:3,3])*10).tolist()),indent=2))
