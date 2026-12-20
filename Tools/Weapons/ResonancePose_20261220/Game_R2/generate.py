from kin import *
from scipy.spatial.transform import Rotation
def v(a):
    return '{'+','.join(('%.8ff'%f if abs(f)>1e-9 else '0.f') for f in a)+'}'
def quat(m):
    q=Rotation.from_matrix(m).as_quat()
    return v(q if q[-1]>=0 else -q)
def emit():
    lines=['// Authored in UE centimetres, unscaled relative to the attachment bone. See Tools/Weapons/ResonancePose_20261220/Game_R2.']
    jobs=json.loads((batch/'mesh_jobs.json').read_text('utf8'))
    tracks={}
    for n,k in plan.items():
        if n.startswith(('ash12_','m16a2_')):
            group=n.rsplit('_',1)[0]+'_0'
        elif n.startswith('svch_') or n=='akm_1':group=n
        else:group=k['grip']
        data=np.load(tmp/(group+'_smooth.npy')) if (tmp/(group+'_smooth.npy')).exists() else np.load(tmp/(group+'_route.npy'))
        raw=data.round(8).tobytes()
        if raw not in tracks:
            index=len(tracks);tracks[raw]=index
            lines.append('static const FKey Route%d[] = { // %s'%(index,group))
            for a in data:
                q=local(a)
                lines.append('    {'+v(q[0,:3,3]*.1)+','+quat(q[0,:3,:3])+',{')
                for b in q[1:]:lines.append('        '+quat(b[:3,:3])+',')
                lines.append('    }},')
            lines.append('};')
        k['idx']=tracks[raw]
    lines.append('static const FStation Stations[] = {')
    for n,k in plan.items():
        R,o=grip_frame(n)
        P=pose(old/n/'now.pose')
        mount=X(P[k['bone'].lower()])
        Q=mount[:3,:3].T
        anchor=Q@(o-mount[:3,3])*.1
        axis=Q@R
        base=Q@(P['hand_l'][:3]-mount[:3,3])*.1
        ads=old/n/'ads.pose'
        a=pose(ads) if ads.exists() else P
        x=X(a[k['bone'].lower()])
        aim=x[:3,:3].T@(a['hand_l'][:3]-x[:3,3])*.1
        # Where the old release pass starts before the R2 pass takes control.
        target=jobs[k['grip']]['package']
        body=k['body'] if k['body']!='false' else ''
        masks=1 if n.startswith(('m4a1_','hk416_','qbz191_','akm_','a762_')) else 2 if n.startswith('ash12_') else 3 if n.startswith(('saiga12k_','m16a2_')) else 4 if n.startswith(('m870_','super90_')) else 0
        lines.append('    {TEXT("%s"),TEXT("%s"),TEXT("%s"),TEXT("%s"),TEXT("%s"),TEXT("%s"),%d,Route%d,%s,%s,%s,%s}, // %s'%(k['weapon'],body,k['mesh'].split('/')[-1],target,target.split('/')[-1],k['bone'],masks,k['idx'],v(anchor),quat(axis),v(base),v(aim),n))
    lines.append('};')
    (here/'ResonanceData.inl').write_text('\n'.join(lines)+'\n',encoding='utf8')
    save(batch/'routes.json',plan)
    print('routes',len(tracks),'stations',len(plan))
if __name__=='__main__':emit()
