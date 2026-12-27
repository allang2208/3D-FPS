"""Re-evaluate all garment pairings and all co-worn rear channels. Keep the original batch frozen."""
from contact27 import *
from fit_scan import *
import paircheck
from saddle_depth import shell,check
from profile_hits import hits
def sweep(ver):
    body,mo,_=read3(ver);cs=contact_map(ver)
    for lod in range(4):
        for pose in ['rest','Rifle.Idle','Crouch.Idle']:
            tag=pose+'_LOD'+str(lod)+'.json'
            rows={}
            for sex in rigs:
                for g in sets:
                    s=g['pieces'][1];leg=g['pieces'][2]
                    revision=ver if sex=='Kaitlin'and g['id']=='blue_mage'else 'Before'
                    f=fields(revision,sex,g,pose)
                    for item in belts:
                        ref=beltref(mo,sex,item,s,leg)
                        assert beltref(mo,sex,item,s,leg,True)==ref
                        gap,mid=belt_points(ref,sex,pose,f['waist'],lod)
                        rows['/'.join((sex,g['id'],item))]=dict(kind='belt',ref=ref,full=sampling(gap),mid=sampling(mid))
                    for item in bags:
                        q=cs[sex,item,s];ref,cargo=packref(body,sex,item,s)
                        assert q['harness']==ref and q['rigid_mesh']==(cargo or '')
                        data=pack_points(ref,sex,pose,q,f,lod)
                        rows['/'.join((sex,g['id'],item))]=dict(kind='pack',ref=ref,rigid=cargo,**dict(zip(('shell','pads','strap','saddle'),map(sampling,data))))
            assert len(rows)==286
            save(cache/ver/tag,rows)
            paircheck.measure(ver,pose,lod)
            for f in (tag,'simultaneous_'+tag):
                save(art/ver/'Measurements'/f,read(cache/ver/f))
def pockets(ver):
    pb,m,_=read3(ver);cs=contact_map(ver)
    entries=[]
    for pose in ['rest','Rifle.Idle','Crouch.Idle']:
        for lod in range(4):
            scores=read(cache/ver/('simultaneous_'+pose+'_LOD'+str(lod)+'.json'))
            for name,score in scores.items():
                if score['deep']==0:continue
                sex,gid,belt,bag=name.split('/')
                g=next(g for g in sets if g['id']==gid)
                q=cs[sex,bag,g['pieces'][1]]
                ref=beltref(m,sex,belt,g['pieces'][1])
                v,a,_=dressed(ref,sex,pose,'spine',lod)
                if q['rigid_mesh']:
                    R,t=placement(q);_,p=shape(q['rigid_mesh'],lod)
                    base=p['v']@R.T+t;faces=p['t']
                else:
                    base,p,_=dressed(q['harness'],sex,pose,'spine',lod)
                    mk=red(q['harness'],lod);f=np.asarray(q['current_and_previous_wpo'])
                    base+=((base-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mk[:,None]
                    faces=p['t'][(mk[p['t']].min(1)>.975)&~np.isin(slots(p),[1,2])]
                amount=rear(v,a['t'],-1.)+rear(base,faces,1.)
                ij=np.argwhere((amount>1.)&(zgrid[None,:]<115.))
                assert len(ij)==score['deep']
                detail=[]
                for i,j in ij[:25]:
                    x=i*STEP-25.;z=zgrid[j]
                    left=hits(v,a['t'],x,z);right=hits(base,faces,x,z)
                    gap=None
                    if len(left)>0 and len(right)>0 and not len(left)%2 and not len(right)%2:
                        gap=min(max(a1-b2,b1-a2)for a1,a2 in left.reshape(-1,2)for b1,b2 in right.reshape(-1,2))
                    detail.append(dict(x=float(x),height=float(z),gap_cm=gap,overlap=float(amount[i,j]),belt=left.tolist(),pack=right.tolist()))
                entries.append(dict(name=name,pose=pose,lod=lod,count=len(ij),detail=detail))
    save(art/ver/'deep.json',entries)
    print('CARRY_DEEP',sum(e['count']for e in entries),len(entries))
def actual_saddles(ver):
    cs=contact_map(ver);summary={}
    for pose in ('rest','Rifle.Idle','Crouch.Idle'):
        records={}
        for sex in rigs:
            for g in sets:
                tree=shell(fields(ver if sex=='Kaitlin'and g['id']=='blue_mage' else 'Before',sex,g,pose))
                for it in bags:
                    q=cs[sex,it,g['pieces'][1]]
                    records['/'.join([sex,g['id'],it])]=check(q['harness'],q,sex,pose,tree)
        allparts=[r for part in records.values()for r in part]
        rows=sum(q['stations']for q in allparts)
        area=round(100*sum(q['over3cm']for q in allparts)/rows,4)
        summary[pose]=dict(stations=rows,over3cm_pct=area,parts=records,missing=[k for k,v in records.items()if not v])
    save(art/ver/'crown.json',summary)
if __name__=='__main__':
    # Import the local evidence function even when base.py has added the parent to sys.path.
    import importlib.util
    spec=importlib.util.spec_from_file_location('contact_summary',tools/'evidence.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    ver=sys.argv[1]
    sweep(ver);pockets(ver);actual_saddles(ver)
    result={v:module.scan(v)for v in ('After',ver)}
    save(art/ver/'assessment.json',result)
    for title,poses_ in result.items():
        for pose,summary in poses_['0'].items():
            print(title,pose,[(k,q['under_pct'],q['over_pct'])for k,q in summary.items()if k in ['full','strap','pads','saddle']])
