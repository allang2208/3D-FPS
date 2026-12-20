"""Grip-only diagnostics on the requested, cooked-for-editor ASH-12 animation paths."""
from common import *
from convert import grip
data=json.loads((OUT/'contacts.json').read_text()) if (OUT/'contacts.json').exists() else {}
if not data:raise RuntimeError('Waiting for the saved animation readback')
report={}
for v,blob in data.items():
    ids={n:i for i,n in enumerate(blob['names'])}
    pose=grip(v)
    solved=pose.copy()
    rows={}
    comp={}
    for key,frames in blob['clips'].items():
        x=np.asarray(frames)
        tf=m.mat(m.mats(x[:,:,3:]),x[:,:,:3])
        rear=tf[:,ids['WPN_RearSight']]
        fwd=m.unit(tf[:,ids['WPN_FrontSight'],:3,3]-rear[:,:3,3])
        right=m.unit(np.cross(rear[:,:3,2],fwd))
        up=np.cross(fwd,right)
        rail=m.mat(np.stack([right,fwd,up],axis=2),rear[:,:3,3])
        local=np.linalg.inv(rail)[:,None]@tf
        fingers=F+[H]
        d=m.norm(local[:,:,:3,3][:,[ids[m.bones[i]] for i in fingers]]-solved[fingers,:3,3])*10
        sample=dict(count=len(d),start_mm=float(d[0].max()),end_mm=float(d[-1].max()))
        if key.startswith('super_sprint_loop'):
            src=PROBE['donors']['M4A1_super_sprint_loop']
            orig=np.array(src['poses'])[:,src['names'].index('hand_l'),:3]
            sample['donor_wrist_max_mm']=float(m.norm(x[:,ids['hand_l'],:3]-orig).max()*10)
        if not key.startswith(('super_','inspect','melee_')):
            sample['locked_max_mm']=float(d.max())
        rows[key]=sample
        if key=='idle':
            for j in fingers:
                # P_local is reflected across Y; convert the reflected bone
                # axes back to the right-handed V9 open bind before skinning.
                pose[j]=local[0,ids[m.bones[j]]]@F_FLIP
                pose[j,:3,:3]=pose[j,:3,:3]@R_CONV[j]
    guard=Guard(v)
    dom=m.wts.argmax(1)
    relevant=np.where(np.isin(dom,F+[H]))[0]
    surf=m.deform(pose[None])[0]
    dist=guard(surf[relevant])*10
    parts={}
    for digit in ['thumb_03','index_03','middle_03','ring_03','pinky_03','middle_metacarpal','index_metacarpal','pinky_metacarpal']:
        sample=dist[dom[relevant]==m.bidx[digit+'_l']]
        parts[digit]=round(float(np.sort(sample)[:5].mean()),3)
    info=dict(anchored_clips=sum('locked_max_mm' in r for r in rows.values()),
              anchored_max_mm=max(r.get('locked_max_mm',0) for r in rows.values()),
              donor_mm=rows['super_sprint_loop']['donor_wrist_max_mm'],
              recatch_mm=rows['super_sprint_out']['end_mm'],surface_gap_mm=parts, max_penetration_mm=float(-dist.min()))
    print(v,info,flush=True)
    report[v]=dict(summary=info,clips=rows)
(OUT/'grip_report.json').write_text(json.dumps(report,indent=1),'utf8')
