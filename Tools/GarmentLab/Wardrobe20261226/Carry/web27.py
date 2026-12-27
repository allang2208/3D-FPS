"""Conservative per-variant lower-webbing weights, with matched main and reduced levels."""
from seat27 import *
from jobs import bagdir
import functools
from scipy.ndimage import gaussian_filter1d
# Do not touch the hanging ends of the strap. Hangers, rigid bodies, colours and support function stay intact.
@functools.lru_cache(18)
def maps(sex,group,pose):
    g=next(q for q in sets if q['id']==group)
    return fields('Before',sex,g,pose)
def stats(field,p,sel,sex):
    bias=7 if sex=='Kaitlin'else 0
    body=(p[:,2]>100.-bias)&(p[:,2]<152.-bias)&sel
    crown=(p[:,2]>133.-bias)&(abs(p[:,1])<10.5)&(abs(p[:,0])>5.)&(abs(p[:,0])<16.)
    h=raster(fill(field['top']),(p[:,0]+22)/STEP,(p[:,1]+18)/STEP)
    gap=headroom(field,p,sex)
    z=body&crown&(h>113.-bias)
    radial=np.where(body&~crown,gap,np.nan)
    top=np.where(z,np.fmax(p[:,2]-h,gap),np.nan)
    return np.fmax(radial,top),z
def cost(gap):
    good=np.nan_to_num(gap,nan=.45)
    return np.sum(np.minimum(50.,np.maximum(0.,.10-good)**2*2.5)+.36*(good<-.2)+.036*np.maximum(0.,np.minimum(good,8.)-2.7)**2)
def skin(a,b,index,factor):
    # Equally transform buckle and keeper points. Keep each input's other bones in their existing ratio.
    out=np.zeros((len(factor),18),'<u2');change=np.flatnonzero(factor>.0005)
    if not len(change):return out
    w=a['w'];ix=np.isin(w['v'],change)
    w=w[ix];keys=np.union1d(w['b'],[index]);weights=np.zeros((len(change),len(keys)))
    weights[np.searchsorted(change,w['v']),np.searchsorted(keys,w['b'])]=w['w']
    weights*=1.-factor[change,None]
    weights[:,np.searchsorted(keys,index)]+=factor[change]
    ids=np.argsort(-weights,axis=1)[:,:8]
    amounts=np.take_along_axis(weights,ids,axis=1)
    data=np.rint(65535.*amounts/amounts.sum(1,keepdims=True)).astype(int)
    data[:,0]+=65535-data.sum(1)
    out[change,0]=(data>0).sum(1)
    out[change,2:2+ids.shape[1]*2:2]=keys[ids]
    out[change,3:2+ids.shape[1]*2:2]=data
    return out
def smoothing(v,values):
    # Lower and upper faces of the same station share a shift.
    dist,i=cKDTree(v).query(v,k=min(len(v),50),distance_upper_bound=2.6)
    i=np.minimum(i,len(v)-1)
    w=np.exp(-.5*(dist/1.2)**2)
    weight=w/w.sum(1,keepdims=True)
    h=np.maximum(0.,(values[i]-.17*dist).max(1))
    for _ in range(3):h=.78*(h[i]*weight).sum(1)+.22*h
    return h
def relax(v,mask,parts,disp,direction,sel,test):
    # Use the tightest of the three poses, not the average distance across poses.
    scans=test([p+disp for p in parts])
    margin=np.minimum.reduce([np.where(np.isfinite(z),z,0.)for z,c in scans])
    free=np.clip(margin-.22,0.,2.05)
    tree=cKDTree(v)
    dist,idx=tree.query(v,k=42,distance_upper_bound=2.5)
    idx=np.minimum(idx,len(v)-1)
    w=np.exp(-.5*(dist/1.18)**2);w/=w.sum(1,keepdims=True)
    limit=np.min(free[idx]+.19*dist,axis=1)
    for _ in range(3):limit=(w*limit[idx]).sum(1)
    freedom=np.minimum(limit,1.85)*(1.-smooth(mask/.48))
    settle=direction*freedom[:,None]
    return settle
def contact_for(ref,sex,g,level,joint=None,blend=0.,guide=None):
    b,a=shape(ref,level)
    xy=a['v'].astype(float)
    mk=red(ref,level)
    fixed=np.flatnonzero(mk<.96)
    v=xy[fixed];mask=mk[fixed];sel=mask<.08
    low=lower(v,mask,sex)
    pos=[dressed(ref,sex,pose,'spine',level)[0][fixed]for pose in phase]
    env=[maps(sex,g['id'],pose) for pose in phase]
    def test(current):
        return [stats(e,p,sel,sex)for e,p in zip(env,current)]
    orig=test(pos)
    if joint is None:
        table=[]
        for j in ['spine_02','spine_03','spine_04','pelvis']:
            shift=[bone(v,sex,j,q)-p for p,q in zip(pos,phase)]
            for w in [0.,.17,.29,.43,.57,.7,.82,.93,1.]:
                if w==0. and table:continue
                points=[p+d*low[:,None]*w for p,d in zip(pos,shift)]
                mid=(low>.03)&sel
                risks=[headroom(e,p[mid],sex) for e,p in zip(env,points)]
                val=cost(risks[1])*1.5+cost(risks[2])+6.*w*w
                table.append((val,j,w))
        _,joint,blend=min(table)
    shift=[bone(v,sex,joint,q)-p for p,q in zip(pos,phase)]
    mix=low*blend
    parts=[p+d*mix[:,None]for p,d in zip(pos,shift)]
    fitted=test(parts)
    if guide is None:
        deficits=[np.nan_to_num(.14-x[0],nan=0.) for x in fitted]
        amount=np.maximum.reduce(deficits)
        # Only relieve a contact that cannot be avoided by spine weights alone.
        amount=np.clip(amount,0.,np.maximum(.12,np.minimum(.95,1.9+deficits[0])))
        amount=smoothing(v,amount)
        bias=7 if sex=='Kaitlin'else 0
        saddle=smooth((v[:,2]+bias-130.)/8.)*smooth((14.-abs(v[:,1]))/6.)
        direction=np.c_[norm(v[:,:2]),np.zeros(len(v))]
        direction[:,2]+=saddle*2.15
        direction=norm(direction)
        d=direction*amount[:,None]*(1.-smooth(mask[:,None]/.7))
        # No deformation of rigid keepers. The displacement is constant within each metal island.
        from belts import components
        mat=slots(a)
        hw=np.unique(a['t'][mat==1])
        affected=np.isin(fixed,hw)
        if affected.any():
            ix=np.searchsorted(fixed,hw[np.isin(hw,fixed)])
            sub=v[ix]
            groups,centers,size,flags=components(sub,cKDTree(sub).query(sub,k=3)[1],None)
            # Match the smooth underlying movement at the fastener centre rather than bending the hardware.
            # Topologically split UVs stay colocated.
            for group in range(len(centers)):
                ids=ix[groups==group]
                if len(ids)>4:d[ids]=d[ids].mean(0)
        # Trial the identical local displacement in all three poses, protecting the reference fit.
        trial=[]
        for scale in (0.,.42,.75,1.,1.17):
            fit=test([p+scale*d for p in parts])
            trial.append((sum(cost(z) for z,_ in fit)+.025*scale*np.sum(amount*amount),scale))
        d*=min(trial)[1]
        pull=relax(v,mask,parts,d,direction,sel,test)
        if affected.any():
            for group in range(len(centers)):
                ids=ix[groups==group]
                if len(ids)>4:pull[ids]=pull[ids].mean(0)
        tests=[]
        for r in (0.,.18,.35,.50,.66,.82,1.):
            results=test([p+d-pull*r for p in parts])
            penalty=sum(cost(z)+.045*np.nansum(np.minimum(9.,np.maximum(z-.98,0.)**2))for z,_ in results)
            penalty+=sum(.48*np.sum(z<-.2) + .70*np.sum(z<-1.) for z,_ in results)
            tests.append((penalty,r))
        d-=min(tests)[1]*pull
        guide=(cKDTree(v),d)
    else:
        tree,d0=guide
        dist,ix=tree.query(v,k=4)
        w=1./np.maximum(dist,.01)
        d=(d0[ix]*(w/w.sum(1,keepdims=True))[:,:,None]).sum(1)
        d[dist[:,0]>1.55]=0
    tested=test([p+d for p in parts])
    def audit(row):
        return [[round(float(cost(k)),3),int((k<-.2).sum()),int((k>3).sum()),round(float(np.nanmin(k)),3)]for k,_ in row]
    report=[audit(orig),audit(tested)]
    motion=np.zeros_like(xy);motion[fixed]=d
    weights=np.zeros(len(xy));weights[fixed]=mix
    sk=skin(a,b,next(i for i,r in enumerate(b)if r['name']==joint),weights)
    return joint,blend,guide,report,motion,sk
def design(version,groups=None):
    base=sources/version
    base.mkdir(exist_ok=True,parents=True)
    records=[];selection={}
    num=0
    for entry in aliases():
        if entry['kind']!='Harness' or entry['item']==bags[3]:continue
        name=entry['id'];gid=entry['sets'][0];sex=entry['sex']
        if groups and gid not in groups:continue
        g=next(g for g in sets if g['id']==gid)
        ref=entry['dest'];x0=base/(name+'.json')
        if x0.is_file():
            row=read(x0);selection[name]=row['reports']
            if row['accepted']:records.append(row)
            continue
        joint,blend,guide,stats,d,sk=contact_for(ref,sex,g,0)
        old,new=stats
        cost0=sum(x[0]for x in old);cost1=sum(x[0]for x in new)
        severity=max(-x[3]for x in old)
        saved=sum(x[1]for x in old)-sum(x[1]for x in new)
        ok=(cost1<.88*cost0 and (saved>=58 or severity>1.5 and cost0>28)) and new[1][0]<=max(25,old[1][0]+5.) and new[2][1]<=old[2][1]+3
        reports=[stats]
        delta=[d];masks=[sk]
        if ok:
            for level in range(1,len(unpack(key(ref))[1])):
                _,_,_,rep,d,sk=contact_for(ref,sex,g,level,joint,blend,guide)
                delta.append(d);masks.append(sk);reports.append(rep)
            if sum(x[0]for rep in reports for x in rep[1])>=sum(x[0]for rep in reports for x in rep[0]):ok=False
        rec=dict(id=name,sex=sex,kind='Harness',skin=True,item=entry['item'],source=ref,source_key=key(ref),sha256=meta(key(ref))['sha256'],
          sets=[gid],shirts=[g['pieces'][1]],weight_joint=joint,blend=blend,reports=reports,accepted=ok)
        if ok:
            path=base/(name+'.corners');raw=Path(str(path)+'.skin')
            with path.open('wb')as f:
                for p in delta:p.astype('<f4').tofile(f)
            with raw.open('wb')as f:
                for p in masks:p.tofile(f)
            target=bagdir.rsplit('/',1)[0]+'/Contact27/'+version+'/SK_'+name
            rec.update(dest=target+'.SK_'+name,file=str(path),patch=sha(path),weights=sha(raw))
            records.append(rec)
            print('FIT',name,joint,blend,round(cost0,2),round(cost1,2),saved,flush=True)
        selection[name]=reports
        save(x0,rec)
    save(stage/version/'selection.json',selection)
    save(stage/version/'garments.json',records)
    print('FIT_PLANNED',len(selection),len(records))
if __name__=='__main__':design(sys.argv[1],sys.argv[2:])
