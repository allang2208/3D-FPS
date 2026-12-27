"""Verify actual bindings and near/far geometry after reopening the new packages."""
from skirt27 import *
from metrics import metrics
from audit import count_errors
from seams import colors
from scipy.sparse import csr_matrix
def diagnose(row):
    source=row['source'];dest=row['dest']
    k=key(dest);before=meta(key(source))
    q=metrics(k);issues=count_errors(q)
    b,old=unpack(key(source));j,new=unpack(k)
    if b!=j or before['skeleton']!=q['skeleton']or before['materials']!=q['materials']:issues.append('skeleton or materials')
    if len(old)!=len(new):issues.append('lod count')
    details=[]
    if row['kind']=='Robe':
        orig=raw_source(temporary/(row['id']+'.source'))
        disk_data=temporary/row['version']/(row['id']+'.reload')
        real=raw_source(disk_data)
        a=orig[1][0];d=real[1][0]
        binding=all(np.array_equal(o['sec'],n['sec']) for o,n in zip(orig[0],real[0]))
        weights=all(np.array_equal(a['w'][k],d['w'][k])for k in a['w'])
        if not binding or not weights or not np.array_equal(a['t'],d['t'])or not d['owned']:issues.append('cloth')
        if sha(disk_data)!=sha(disk_data.with_suffix('.saved')):issues.append('cloth readback')
        details.append(dict(layer='physical',bindings=binding,mask_equal=weights,vertices=len(d['v']),triangles=len(d['t']),before=folds(None,a['v'],a['t']),after=folds(None,d['v'],d['t'])))
        if details[-1]['after'][0]>0:issues.append('physical')
        for level,(a,d)in enumerate(zip(old,new)):
            t1=a['t'][slots(a)==4];t2=d['t'][slots(d)==4]
            s,t=folds(a,a['v'],t1),folds(d,d['v'],t2)
            if t[0]:issues.append('reversal')
            before_pose=dressed(source,'Kaitlin','Rifle.Idle','waist',level)[0];after_pose=dressed(dest,'Kaitlin','Rifle.Idle','waist',level)[0]
            details.append(dict(layer=level,before=s,after=t,rifle_before=folds(a,before_pose,t1),rifle_after=folds(d,after_pose,t2)))
    elif row['kind']=='Cargo':
        patch=np.fromfile(row['file'],'f').reshape(-1,6)
        if not np.array_equal(patch[:,:3],old[0]['v']):raise ValueError(row['id'])
        predicted=patch[:,:3]+patch[:,3:]
        measured=new[0]['v']
        dist=cKDTree(predicted).query(measured,workers=2)[0]
        reverse=cKDTree(measured).query(predicted,workers=2)[0]
        if np.max(dist)>.003 or np.max(reverse)>.003:issues.append(('wall',float(dist.max()),float(reverse.max())))
        if len(new)!=4 or any(len(a['t'])<=len(b['t'])for a,b in zip(new,new[1:])):issues.append('distance')
        details.append(dict(layer='rigid shell',max_shift_cm=float(np.max(np.linalg.norm(patch[:,3:],axis=1))),max_error_cm=float(dist.max()),reverse_cm=float(reverse.max()),levels=[len(z['t'])for z in new]))
    else:
        d=np.fromfile(row['file'],'f').reshape(-1,3)
        intended=np.fromfile(row['file']+'.skin','<u2').reshape(-1,18)if row.get('weights')else None
        cursor=0
        for level,(a,n,oldc,newc)in enumerate(zip(old,new,colors(source,old),colors(dest,new))):
            end=cursor+len(a['v'])
            v=a['v']+d[cursor:end]
            c=cKDTree(np.c_[v,oldc.astype(float)*.03])
            dist,ix=c.query(np.c_[n['v'],newc.astype(float)*.03],workers=2)
            missing=dist>.0012
            if missing.any():issues.append(('wrong position or mask',level,int(missing.sum())))
            def bone_matrix(mesh):
                w=mesh['w']
                return csr_matrix((w['w'],(w['v'],w['b'])),shape=(len(mesh['v']),len(b)))
            expected=bone_matrix(a)
            if intended is not None:
                patch=intended[cursor:end]
                changed=patch[:,0]>0
                mod=csr_matrix((patch[:,3::2].flatten()/65535.,(np.repeat(np.arange(len(v)),8),patch[:,2::2].flatten())),shape=expected.shape)
                expected=expected.multiply((~changed)[:,None]).tocsr()+mod
            actual=bone_matrix(n)
            diff=abs(actual-expected[ix])
            err=diff.max(axis=1).toarray().ravel()
            bad=np.flatnonzero(err>.0001)
            # Resolve shared UV corners against all coincident candidates.
            if len(bad):
                cands=c.query_ball_point(np.c_[n['v'][bad],newc[bad].astype(float)*.03],r=.0012)
                for u,nn in zip(bad,cands):
                    if nn:err[u]=np.min(np.max(abs(expected[nn].toarray()-actual[u].toarray()),axis=1))
            if err.max()>.0001:issues.append(('skin',level,int((err>.0001).sum()),float(err.max())))
            if abs(len(a['t'])-len(n['t']))>max(4,len(a['t'])*.0002)or a['uv']!=n['uv']:issues.append(('detail loss',level))
            details.append(dict(layer=level,corners=len(ix),max_dist=float(dist.max()),max_weight_error=float(err.max()),colour_mismatches=int((oldc[ix]!=newc).any(1).sum()),before=len(a['t']),after=len(n['t'])))
            cursor=end
        if cursor!=len(d):issues.append('unused patch')
    return dict(id=row['id'],ref=dest,digest=q['sha256'],issues=issues,details=details,levels=q['lods'])
def run(version):
    path=stage/version/'saved.json'
    proof=deliver/(version+'.json')
    done=read(proof)if proof.exists()else {}
    for k,row in read(path).items():
        if k in done:continue
        result=diagnose(row)
        done[k]=result
        if result['issues']:print(k,result['issues'],flush=True)
        if len(done)%12==0:save(proof,done);print('contacts',len(done),flush=True)
    save(proof,done)
    print(version,len(done),'files',sum(bool(r['issues'])for r in done.values()),'issues')
if __name__=='__main__':run(sys.argv[1])
