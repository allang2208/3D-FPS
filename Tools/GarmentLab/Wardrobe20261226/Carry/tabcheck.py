from binding import aliases
from fit_scan import *
cs=contact_map('After')
jobs=read(ac/'R1/surface_jobs.json')
bands=[np.load(cache/'BeltR3'/(name+'.npz'))for name in ('rest','Rifle.Idle','Crouch.Idle')]
def check(r):
    tag=r['sets'][0];sex=r['sex'];q=cs[sex,r['item'],r['shirts'][0]]
    R,pos=placement(q)
    a=shape(r['source'])[1]
    matrix=np.fromfile(r['file'],'f').reshape(-1,6)
    v=(matrix[:,:3]+matrix[:,3:])@R.T+pos
    old=shape(r['former_cargo'])[1]['v']@R.T+pos
    raw=matrix[:,:3]
    rear_wall=(raw[:,2]<-16)&(raw[:,1]<-12)
    dp=rear(v,a['t'],1.);dq=rear(old,a['t'],1.)
    group=tag if tag not in ('Default','Charcoal')else 'ranger_field'
    limit=np.max([b[sex+'_'+group].max(0) for b in bands],0)
    delta=dp+limit
    support=next(row for row in aliases()if row.get('sex')==sex and row['item']==bags[4] and row['sets']==r['sets'] and row['kind'].endswith('Harness'))['support']
    print(r['id'],round(float(delta.max()),3),int((delta>1.).sum()),np.round([np.max(np.abs(old.min(0)-v.min(0))),np.max(np.abs(old.max(0)-v.max(0))),np.max(np.abs(matrix[rear_wall,4]))],2),flush=True)
for r in jobs:check(r)
