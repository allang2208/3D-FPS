"""Resolve the >10 mm projection candidates by intersecting the individual mesh layers on each ray."""
from fit_scan import *
def hits(v,t,x,z):
    use=(v[t,0].min(1)<=x)&(v[t,0].max(1)>=x)&(v[t,2].min(1)<=z)&(v[t,2].max(1)>=z)
    p,q,r=v[t[use]].astype(float).transpose(1,0,2)
    c=q-p;e=r-p
    det=c[:,0]*e[:,2]-c[:,2]*e[:,0]
    nz=np.where(abs(det)>1.e-10,det,np.nan)
    h=x-p[:,0];j=z-p[:,2]
    a=(h*e[:,2]-j*e[:,0])/nz;b=(c[:,0]*j-c[:,2]*h)/nz
    y=p[:,1]+a*c[:,1]+b*e[:,1]
    return np.sort(y[(a>=0)&(b>=0)&(a+b<=1)&(y<0)])
def check():
    pb,m,_=read3('After');report=[];samples=0;small=0;total=0
    cs=contact_map('After')
    for path in sorted((cache/'After').glob('simultaneous*')):
        lod=int(path.stem[-1]);pose=path.stem[13:-5]
        rows=read(path);total+=len(rows)
        for identifier,rec in rows.items():
            samples+=rec['samples'];small+=rec['overlap']
            if not rec['deep']:continue
            sex,gid,belt,bag=identifier.split('/')
            shirt=next(g for g in sets if g['id']==gid)['pieces'][1]
            q=cs[sex,bag,shirt]
            assert pose=='rest' and q['rigid_mesh']
            R,pos=placement(q)
            ref=beltref(m,sex,belt,shirt)
            a=shape(ref,lod)[1];b=shape(q['rigid_mesh'],lod)[1]
            v=a['v'];p=b['v']@R.T+pos
            d=rear(v,a['t'],-1.)+rear(p,b['t'],1.)
            rays=np.argwhere(d>1.)
            assert len(rays)==rec['deep']
            for i,j in rays:
                x=i*STEP-25;z=zgrid[j]
                h=hits(v,a['t'],x,z);k=hits(p,b['t'],x,z)
                assert len(h)>0 and len(k)>0 and not len(h)%2 and not len(k)%2
                gap=min(max(u-s,t-w)for u,w in h.reshape(-1,2)for t,s in k.reshape(-1,2))
                report.append(dict(variant=identifier,pose=pose,level=lod,x=float(x),z=float(z),projected=float(d[i,j]),belt_y=h.tolist(),pack_y=k.tolist(),gap_cm=float(gap)))
    assert total==8736
    save(art/'Compare/deep.json',dict(pairs_and_levels=total,common_samples=samples,over_2mm=small,over_10mm=len(report),intersections=sum(q['gap_cm']<=0 for q in report),details=report))
    print('CARRY_DEEP',total,samples,small,len(report),[round(r['gap_cm'],4)for r in report])
if __name__=='__main__':check()
