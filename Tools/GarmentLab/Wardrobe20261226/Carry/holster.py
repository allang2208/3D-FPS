"""Rake the rigid quiver and its five-arrow frame together, following the existing hanger weights."""
from binding import aliases,ac,cache,read,save
from quiver_sweep import mount,tips
from spans import *
import shutil
def design():
    pb,m,defs=read3('After')
    rows=[]
    solutions=read(cache/'FittedSolutions.json')
    assert len(solutions)==22
    prior=read(ac/'R1/replacements_pre_seat.json')
    selected=[r for r in read(ac/'R1/jobs.json')if r['kind']=='belt'and r['item']==belts[-1]]
    assert len(selected)==22
    for r in selected:
        if r['id']in prior:r.update(prior[r['id']])
        ref=r['source'];sex=r['sex']
        q=route(m,sex,r['item'],r['shirts'][0])['quiver_motion']
        spec=solutions[r['id']];origin=np.array(spec['origin'])
        rot=np.array(spec['basis']);shift=np.array(spec['shift'])
        fun=lambda p:(p-origin)@rot.T+origin+shift
        new=dict(q,arrow_up=(rot@np.array(q['arrow_up'])).tolist(),arrow_tips=fun(np.array(q['arrow_tips'])).tolist())
        delta=proposed(r)
        cursor=0;bounds=[]
        for i,d in enumerate(unpack(key(ref))[1]):
            v,t,mk,ws=mesh(d,red(ref,i),i)
            part=delta[cursor:cursor+len(v)];cursor+=len(v)
            pos=v+part
            # The fixed ring and belt stay in their existing locations. The supple portion of the hanger takes the diagonal.
            part+=((fun(pos)-pos)*mk[:,None]).astype('f')
            bounds.append((v+part)[mk>.99])
        assert cursor==len(delta) and np.linalg.norm(delta,axis=1).max()<15.95
        cloud=np.vstack(bounds)
        new.update(bounds_min=cloud.min(0).tolist(),bounds_max=cloud.max(0).tolist())
        target=cache/'Holster'/(r['id']+'.bin')
        target.parent.mkdir(exist_ok=True,parents=True)
        delta.tofile(target)
        shutil.copyfile(r['file']+'.split',str(target)+'.split')
        path=r['dest'];name=path.split('.')[-1]
        row=dict(r,dest=path.split('/R1/')[0]+'/R1/Holster/'+name+'.'+name,file=str(target),patch=sha(target),
                 previous_mount=path,quiver_motion=new,old_motion=q,rake_matrix=rot.tolist(),shift_cm=shift.tolist())
        rows.append(row)
        print(r['id'],np.round(shift,2),flush=True)
    save(ac/'R1/holster_jobs.json',rows)
if __name__=='__main__':design()
