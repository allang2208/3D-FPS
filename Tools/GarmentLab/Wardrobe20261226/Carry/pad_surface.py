"""Keep outer pocket faces in front of the lumbar clearance deformation. Enforce a monotone depth mapping."""
from binding import aliases
from fit_scan import *
def fix(r,cs):
    k=r['source_key']
    raw=np.fromfile(r['file'],'f').reshape(-1,6).astype(float)
    q=cs[r['sex'],r['item'],r['shirts'][0]]
    R,pos=placement(q)
    _,a=shape(r['source'])
    p=raw[:,:3]@R.T+pos
    v=(raw[:,:3]+raw[:,3:])@R.T+pos
    t=a['t']
    # The contact side alone constrains the squeeze. Never apply a new translation to a depth-disconnected front pocket.
    front=rear(p,t,1.)
    limit=rear(v,t,1.)
    valid=(front>-998)&(limit>-998)
    # Fit a compression ratio along each depth column, bound by a smooth profile. Movement is
    # exactly zero at the outer zipper. The inside keeps enough clearance for every worn belt.
    ymin=pos[1]-12.
    active=valid&(front>ymin+.25)
    ratio=fill(np.where(active,np.clip((front-limit+.18)/np.maximum(.2,front-ymin),0.,.93),-999))
    ratio=gaussian_filter(maximum_filter(ratio,size=(5,5)),(2.5,2.5))
    x=(p[:,0]+25)/STEP;z=(p[:,2]-Z0)/STEP
    lower=smooth((-raw[:,2]-7.)/8.)
    q=np.maximum(0.,p[:,1]-ymin)
    for it in range(3):
        compress=np.minimum(15.25,q*raster(ratio,x,z))
        adjusted=v.copy()
        adjusted[:,1]+=lower*(p[:,1]-compress-v[:,1])
        current=rear(adjusted,t,1.)
        leaks=np.where(active,np.clip(current-limit,0.,2.)/np.maximum(4.,front-ymin),0.)
        ratio=np.clip(ratio+gaussian_filter(maximum_filter(leaks,7),2.),0.,.95)
    raw[:,3:]=(adjusted-p)@R
    if np.linalg.norm(raw[:,3:],axis=1).max()>15.5:raise RuntimeError(r['id'])
    def risk(q):
        e=np.linalg.norm(np.diff(q[t],axis=1),axis=2)/np.maximum(.001,np.linalg.norm(np.diff(p[t],axis=1),axis=2))
        edge=np.max(raw[t,1],axis=1)<-9.
        return [int(((e>2.)|(e<.5)).sum()),int(((e[edge]>1.7)|(e[edge]<.6)).sum()),round(float(np.percentile(e,99.9)),2)]
    before,after=risk(v),risk(adjusted)
    new=rear(adjusted,t,1.)
    excess=(new-limit)[valid]
    print(r['id'],before,after,'toward body',round(float(excess.max()),2),'peak',round(float(np.max(abs(raw[:,4]))),2),flush=True)
    out=cache/'Surface'/(r['id']+'.bin')
    out.parent.mkdir(exist_ok=True,parents=True)
    raw.astype('f').tofile(out)
    row=dict(r,file=str(out),patch=sha(out),former_cargo=r['dest'],dest=r['dest'].replace('/R1/'+r['kind']+'/','/R1/Surface/'),original_stretch=before,refitted_stretch=after)
    return row
def main():
    jobs=[];cs=contact_map('After')
    for r in aliases():
        if r['kind']not in ('Cargo','AuxCargo')or r['item']!=bags[4]:continue
        jobs.append(fix(r,cs))
    save(ac/'R1/surface_jobs.json',jobs)
if __name__=='__main__':main()
