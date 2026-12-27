"""Crown and inner-seat distances to the nearest sampled outer surface, independently of silhouette rays."""
from fit_scan import *
def shell(field):
    # Each support point lies on a source triangle; points are not interpolated over empty space.
    r=field['radial']
    x,y=np.nonzero((r>2.) & (zgrid[:,None]>118.))
    polar=np.c_[dirs[y]*r[x,y,None],zgrid[x]]
    t=field['top'];a,b=np.nonzero(t>117.)
    top=np.c_[a*STEP-22.,b*STEP-18.,t[a,b]]
    return cKDTree(np.vstack([polar,top]))
def check(ref,q,sex,label,tree):
    v,a,b=dressed(ref,sex,label,'spine')
    mask=red(ref);f=np.asarray(q['current_and_previous_wpo'])
    v+=((v-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
    result=[]
    zoff=0 if sex=='Jason'else 7
    for side in (-1.,1.):
        fixed=(mask<.14)&(v[:,2]>133.-zoff)&(side*v[:,0]>4.5)&(side*v[:,0]<20.)&(abs(v[:,1])<10.5)
        p=v[fixed]
        if len(p)<4:continue
        gap,_=tree.query(p)
        # Front-to-back stations, use the inside edge at each cross section.
        index=np.floor(p[:,1]+11).astype(int)
        depth=np.full(23,np.inf);np.minimum.at(depth,index,gap)
        support=depth[np.isfinite(depth)]
        result.append(dict(side='R'if side>0 else 'L',stations=len(support),pts=len(p),within_cm=int((support<1.).sum()),minimum_cm=round(float(gap.min()),3),median_cm=round(float(np.median(support)),3),p90_cm=round(float(np.percentile(support,90)),3),over3cm=int((support>3.).sum())))
    return result
def build():
    report={}
    for pose in ('rest','Rifle.Idle','Crouch.Idle'):
        for ver in ['Before','After']:
            cs=contact_map(ver)
            records={}
            for sex in rigs:
                for g in sets:
                    tree=shell(fields('Before',sex,g,pose))
                    for it in bags:
                        q=cs[sex,it,g['pieces'][1]]
                        records['/'.join([sex,g['id'],it])]=check(q['harness'],q,sex,pose,tree)
            allparts=[r for x in records.values()for r in x]
            missing=[k for k,p in records.items()if not p]
            rows=sum(q['stations']for q in allparts)
            area=round(100*sum(q['over3cm']for q in allparts)/rows,3)
            print(ver,pose,len(allparts),len(missing),rows,area,np.round(np.percentile([r['median_cm']for r in allparts],[25,50,95,100]),2),flush=True)
            report[ver+'_'+pose]=dict(stations=rows,over3cm_pct=area,missing=missing,parts=records)
    save(art/'Compare/saddles.json',report)
if __name__=='__main__':build()
