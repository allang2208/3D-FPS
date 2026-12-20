"""Evaluate native UE support-arm samples, midframes and stress-view skin controls."""
from skin import *
from scipy.spatial import ConvexHull
CAM=R.from_euler('z',90,degrees=True).as_matrix()
ALT=R.from_euler('ZYX',[94,-4,6],degrees=True).as_matrix()
offset=np.array([6.,2.,3.])
I8=[0,1,2,3,4,5,25,26]
def load(v):
    names=[];lo={}
    for s in (W/(v+'.txt')).read_text().splitlines():
        k,n=s.split();lo[k]=len(names);names += [k]*int(n)
    raw=np.memmap(W/(v+'.bin'),'f',mode='r').reshape(len(names),6,44,7)
    return np.array(names),lo,raw
def mats(q):
    return m.mat(m.mats(q[...,3:]),q[...,:3])
def norm(y):return np.linalg.norm(y,axis=-1)
def angle(x,y):
    return np.rad2deg(np.arccos(np.clip((m.unit(x)*m.unit(y)).sum(-1),-1,1)))
@lru_cache(maxsize=4)
def weights(kind):
    p,w,rest,faces,_=meshdata(kind)
    # Whole cut edge, plus the nearby clavicle-weighted sleeve / skin surface.
    xyz,ids=np.unique(p.round(4),axis=0,return_inverse=True)
    tris=ids.ravel()[faces]
    e,c=np.unique(np.sort(np.vstack([tris[:,(0,1)],tris[:,(1,2)],tris[:,(2,0)]]),1),axis=0,return_counts=True)
    edge=np.isin(ids.ravel(),np.unique(e[c==1]))
    length=norm(p-rest[1,:3,3])
    use=((edge&(length<=12.))|((w[:,0]>.003)&(length<12.)))&(w[:,[0,1,25,26]].sum(1)>.49)
    return p[use], w[use][:,[0,1,25,26]],rest[[0,1,25,26]]
def project(q,kind,cam,off,tan):
    p,w,rest=weights(kind)
    transforms=q[:,[0,1,6,7]]@m.inv(rest)
    # Each rim point is a weighted transform of the live reference mesh.
    control=(w[:,:,None]*np.column_stack([p,np.ones(len(p))])[:,None,:]).reshape(len(p),-1)
    normal=np.array([tan,0.,1.])
    normal=normal/m.norm(normal)
    matrix=((normal@cam)@transforms[:,:,:3,:]).reshape(len(q),-1)
    # Other shoulder weights are on spine_03/04. Both use the unanimated reference.
    rest=(p@(normal@cam))*(1.-w.sum(1))
    return np.concatenate([(matrix[a:a+512]@control.T+rest).max(1) for a in range(0,len(matrix),512)])+off@normal
def metrics(raw,c,cam,off,tan,kind):
    q=mats(raw);p=q[:,:,:3,3]
    s=p[:,1];e=p[:,2];h=p[:,5]
    axis=m.mv(q[:,5,:3,:3],c)
    up=e-s;fr=h-e
    wrist=angle(axis,fr)
    roll_delta=np.degrees(R.from_matrix(q[1:,1,:3,:3]@q[:-1,1,:3,:3].swapaxes(1,2)).magnitude())
    # The last twist helper meets the wrist. Compare their bind-relative
    # orientation change, removing the bend about the transverse axis.
    rest=meshdata('skin')[2]
    orientations=q[:,[4,5],:3,:3]@rest[[4,5],:3,:3].transpose(0,2,1)
    err=orientations[:,1]@orientations[:,0].transpose(0,2,1)
    quat=R.from_matrix(err).as_quat()
    twist=2.*np.rad2deg(np.arctan2(np.abs((quat[:,:3]*m.unit(fr)).sum(1)),np.abs(quat[:,3])))
    return dict(wrist=wrist,axial_wrist=twist,elbow=angle(up,fr),reach=norm(s-h)/(norm(up)+norm(fr)),
                L1=norm(up),L2=norm(fr),upper_step=np.r_[0.,roll_delta],
                shoulder_step=np.r_[0.,norm(np.diff(s,axis=0))],
                fore_step=np.r_[0.,np.degrees(R.from_matrix(q[1:,2,:3,:3]@q[:-1,2,:3,:3].swapaxes(1,2)).magnitude())],
                **{b:project(q,b,cam,off,tan) for b in kind})
def fixed_palm(a,names):
    active=~np.array([k.startswith(('inspect','melee')) or 'super_sprint' in k for k in names])
    z=mats(a[active])
    rel=m.inv(z[:,-1])[:,None]@z[:,5:25]
    pos=rel[:,:,:3,3]
    first=pos[np.where(names[active]=='idle')[0][0]]
    return norm(pos-first).max(1).max()*10.
def run(v):
    names,lo,raw=load(v)
    _,_,ref,_,_=meshdata('skin')
    c=m.unit(ref[5,:3,:3].T@(ref[5,:3,3]-ref[2,:3,3]))
    print('clips',v,len(names),len(lo),flush=True)
    results={}
    for f,fam in enumerate(families):
        r=raw[:,f].astype('d')
        row=results[fam]={}
        for label,track,cam,off,tan,types in [
                ('old',r[:,:8],CAM,np.zeros(3),.77,['skin']),
                ('new',r[:,8:36][:,I8],CAM,np.zeros(3),.85,['skin','sleeve','chain']),
                ('wide',r[:,36:],ALT,offset,1.08,['skin','sleeve','chain'])]:
            ms=metrics(track,c,cam,off,tan,types)
            for k in lo:
                i=lo[k]
                for field in ['upper_step','fore_step','shoulder_step']:ms[field][i]=0
            x=row[label]={}
            for k,y in ms.items():
                x[k]=[round(float(y.min()),5),round(float(y.max()),5),str(names[y.argmax()]),int(y.argmax()-lo[names[y.argmax()]])]
            x['exposed']=int((ms['skin']>0).sum())
            x['steady_wrist']=round(float(ms['wrist'][np.isin(names,['idle','walk_loop','jog_loop','aim_idle','sprint_loop','reload','reload_empty','fire'])].max()),3)
        row['plant_mm']=round(float(fixed_palm(r[:,8:36],names)),4)
        b=row['new']
        print(v,fam,'rim',row['old']['skin'][1],b['skin'][1],row['wide']['chain'][1],'bend',b['elbow'][:2],'wr',b['wrist'][1],b['steady_wrist'],'armstep',b['upper_step'][1:],b['shoulder_step'][1:],'hold',row['plant_mm'],flush=True)
    (W/(v+'_metrics.json')).write_text(json.dumps(results,indent=1),'utf8')
if __name__=='__main__':
    for v in sys.argv[1:] or variants:run(v)
