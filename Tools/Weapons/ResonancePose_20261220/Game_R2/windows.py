from kin import *
from scipy.spatial.transform import Rotation
from scipy.ndimage import binary_closing
def mats(tr,withscale=True):
    a=np.broadcast_to(np.eye(4),(*tr.shape[:-1],4,4)).copy()
    a[...,:3,:3]=Rotation.from_quat(tr[...,3:7].reshape(-1,4)).as_matrix().reshape(*tr.shape[:-1],3,3)
    if withscale:a[...,:3,:3]*=tr[...,None,7:]
    a[...,:3,3]=tr[...,:3]
    return a
def samples(n,d):
    frames=d['frames'];t=np.array([f[0] for f in frames])
    a=np.array([f[1:] for f in frames],dtype='d')
    root=mats(a[:,2 if n=='m870_0' else 0],False)
    pose0=mats(a[:,1])
    if d['chain'] and a.shape[1]>=10:
        chain=d['chain']
        L=mats(a[:,-4:])
        p=mats(a[:,-8])@np.linalg.inv(L[:,0])
        for j,k in enumerate(chain):
            v=L[:,j].copy()
            if k in d['tracks']:
                times,keys=d['tracks'][k]
                K=np.array(keys).reshape(-1,10)
                idx=np.clip(np.searchsorted(times,t)-1,0,len(K)-1)
                nxt=np.clip(idx+1,0,len(K)-1)
                w=((t-np.array(times)[idx])/np.maximum(1.e-7,np.array(times)[nxt]-np.array(times)[idx])).clip(0,1)[:,None]
                d0=K[idx];d1=K[nxt];d1[:,3:7]*=np.where((d0[:,3:7]*d1[:,3:7]).sum(1)>0,1,-1)[:,None]
                delta=d0*(1-w)+d1*w
                v[:,:3,:3]=mats(delta,False)[:,:3,:3]@v[:,:3,:3]
                v[:,:3,3]+=delta[:,:3]
            p=p@v
        pose0=p
    pose=np.linalg.inv(root)@pose0
    return t,pose[:,:3,3]
def produce():
    table=json.loads((batch/'routes.json').read_text('utf8'))
    chunks=[];report={};lines=['// Seconds in each source sequence. Negative bounds continue into the adjacent phase.']
    for fn in sorted(tmp.glob('*_motion.gz')):
        n=fn.name.split('_motion')[0]
        clips=[d for d in json.load(gzip.open(fn,'rt')) if d]
        if not clips:continue
        idle=next((d for d in clips if d['name'].lower().endswith('_idle') and 'aim_' not in d['name'].lower()),None)
        if not idle:print('NO_IDLE',n);continue
        base=samples(n,idle)[1][0]
        baseADS=next((samples(n,d)[1][0] for d in clips if d['name'].lower().endswith('aim_idle')),base)
        report[n]={}
        for d in clips:
            name=d['name'];lower=name.lower()
            if lower.endswith('_idle'):continue
            t,x=samples(n,d);length=t[-1];dist=np.minimum(np.linalg.norm(x-base,axis=1),np.linalg.norm(x-baseADS,axis=1))
            moving=dist>6.5
            # Absorb brief pauses at the edge of the fore-end. Keep a real re-grasp between separate strokes.
            moving=binary_closing(np.pad(moving,6,mode='edge'),structure=np.ones(5,bool))[6:-6]
            segments=[]
            for j,k in np.flatnonzero(np.diff(np.r_[0,moving.astype(int),0])).reshape(-1,2):
                if k-j<2 or dist[j:k].max()<8.:continue
                first=j<=1 and dist[0]>6.5
                last=k==len(t) and dist[-1]>6.5
                rise=.134 if 'sprint' in lower else .16
                # Let the fingers unlock just before the native wrist departs. Avoid taking time from magazine contact.
                b=-1. if first else max(0.,t[j]-rise*.73)
                q=-1. if first else max(b+.055,min(length,t[j]+rise*.36))
                r=-1. if last else max(0.,t[k-1]-.045)
                e=-1. if last else min(length,t[k-1]+.135)
                if e>=0 and r>=e:r=max(0.,e-.04)
                if segments and segments[-1][3]>=0 and b>=0 and b<segments[-1][3]+.04:
                    old=segments.pop();b,q=old[:2]
                segments.append([b,q,r,e])
            if not segments:segments=[[0.,0.,-1.,-1.]]
            report[n][name]=dict(length=round(float(length),4),max_cm=round(float(max(dist)),3),entry_cm=round(float(dist[0]),2),exit_cm=round(float(dist[-1]),2),segments=segments)
            routes={item['idx'] for item in table.values() if item['weapon']==table[n]['weapon']}
            for idx in routes:
                for r in segments:chunks.append((name,idx,r))
    # A route can be shared by multiple receiver-only variants.
    for name,group,row in sorted(chunks,key=lambda v:(v[1],v[0],v[2][0])):
        lines.append('    {FName(TEXT("%s")),%d,%.6ff,%.6ff,%.6ff,%.6ff},'%((name,group)+tuple(row)))
    if not chunks:lines.append('    {NAME_None,-1,0.f,0.f,0.f,0.f},')
    ids=[v['idx'] for v in table.values()]
    groups=sorted(set(ids));ranges=[sum(c[1]<j for c in chunks) for j in range(max(groups)+2)]
    data='static const int32 RouteId[] = {'+','.join(map(str,ids))+'};\n'
    data+='static const int32 WindowOffsets[] = {'+','.join(map(str,ranges))+'};\n'
    data+='static const FWindow Windows[] = {\n'+'\n'.join(lines)+'\n};\n'
    (here/'ResonanceWindows.inl').write_text(data,encoding='utf8')
    save(batch/'motion_windows.json',report)
    print('Batches',len(report),'clips',sum(len(x) for x in report.values()),'segments',len(chunks))
if __name__=='__main__':produce()
