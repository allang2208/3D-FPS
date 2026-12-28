"""Temporary proof matrices for static mechanical fit at the native reload extremes."""
from binding import *
from scipy.spatial.transform import Rotation
rows={}
for archive,tail in [(GMA,'vm_iw9_charlie725.mdl'),(GMA.parents[1]/'3258297368/gmpublisher.gma','c_shot_725.mdl')]:
    d=load(archive,tail);pose=bind(d)
    group=['j_barrel','j_trigger','j_safety','j_breakaction','j_ejectorbottom','j_ejectortop']
    root=json.loads((BASE/'Rig.json').read_text())['points']
    states=[]
    for k in range(u32(d,188)):
        seq=u32(d,192)+k*212
        key=d[seq+u32(d,seq+4):].split(b'\0')[0].decode('ascii')
        if key!='reload':continue
        for idx,f in enumerate(frames(d,seq,group)):
            result={}
            for j in group:
                delta=f[j]@pose[j]
                X=np.eye(4);X[:3,:3]=B@delta[:3,:3]@B
                anchor=np.linalg.inv(pose[j])[:,3]
                if tail.startswith('vm'):
                    t=proj((delta@anchor)[:3])
                else:
                    # Retarget onto the new prop's matching pivot. Upper/lower extraction follows the moving carrier.
                    if j.startswith("j_ejector"):
                        car=f['j_barrel']@pose['j_barrel']
                        local=(np.linalg.inv(car)@delta@anchor-anchor)[:3]
                        t=(np.array(result['j_barrel'])@np.r_[np.array(root[j])+B@local/L,1])[:3]
                    else:t=np.array(root[j])+B@(delta@anchor-anchor)[:3]/L
                X[:3,3]=t-X[:3,:3]@root[j]
                result[j]=X.tolist()
            states.append((idx,float(Rotation.from_matrix(np.array(result['j_barrel'])[:3,:3]).magnitude()),result))
    selected=[states[0],max(states,key=lambda row:row[1]),states[-1]]
    rows[tail]=selected
    print(tail,[(c,round(a*180/pi,2)) for c,a,m in selected])
(WORK/'fit_samples.json').write_text(json.dumps(rows))
