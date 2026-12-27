from spans import *
from binding import aliases
import shutil
rpath=ac/'R1/far_jobs.json'
jobs=read(rpath)
for r in jobs:
    if r['sex']!='Kaitlin'or 'bandit_marksman'not in r['sets']or r['item']not in belts[:2]:continue
    if disk(r['dest']).exists():raise RuntimeError('already stored')
    if r.get('seated'):continue
    ref=r['source'];lo=unpack(key(ref))[1];x=proposed(r)
    for l in [1,2]:
        v,t,m,w=mesh(lo[l],red(ref,l),l)
        q=x[-len(v):] if l==2 else x[r['levels'][0]['added_vertices']+len(lo[0]['v']):][:len(v)]
        xx,yy,z=(v+q).T
        if r['item']==belts[1]:q[:,2]-=1.32*np.exp(-.5*((xx+2.55)/3.4)**2)*smooth((-yy-7.)/4.)
        if r['item']==belts[0]and l==2:q[:,2]-=.9*np.exp(-.5*((xx+12.6)/3.4)**2)*smooth((-yy-7.)/4.)
    new=Path(r['file']).with_suffix('.seated')
    x.tofile(new);shutil.copyfile(r['file']+'.split',str(new)+'.split')
    r.update(file=str(new),patch=sha(new),seated=True)
    print(r['id'])
save(rpath,jobs)
