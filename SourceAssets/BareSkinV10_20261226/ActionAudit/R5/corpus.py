"""Pin the exact indices of ALL residual poses before fitting. No baked overrides."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from guarded import *
import grip_layers,gzip
V=D/'R5'
profiles={r['id']:r for r in load(D/'grips.json')}
def seq(r,v):
    return grip_layers.inputs(v,profiles[r['id']]) if r.get('id') else v.inputs(Anim(r['path']))
def extract(r,v):
    x=seq(r,v)
    met,c,_=simulate(v,x,96)
    assert int(c.sum())==r['total']
    chosen=np.flatnonzero((met['l']+met['r'])>0)
    record=dict(**r,index=chosen.tolist(),faces=v.faceid[c>0].tolist())
    return record,x[chosen]
def grouped():
    groups=collections.defaultdict(list)
    for row in map(json.loads,gzip.open(D/'matched.jsonl.gz','rt')):
        r=row['after']
        groups[r['mesh']+'_'+r['leader']].append(r)
    return groups
if __name__=='__main__':
    t=time.time();folder=V/'bank';folder.mkdir(exist_ok=True)
    z=[]
    with ThreadPoolExecutor(7)as pool:
        for pair,rs in sorted(grouped().items()):
            fail=[r for r in rs if r['total']]
            if not fail:continue
            v=compact(*pair.split('_'),'lod')
            data=list(pool.map(lambda r:extract(r,v),fail))
            z.extend(a for a,x in data)
            np.save(folder/(pair+'.npy'),np.concatenate([x for a,x in data]))
            print(pair,len(z),round(time.time()-t,2),flush=True)
    save(V/'failing.json',z)
    print('DONE',len(z),sum(len(x['index'])for x in z),sum(r['total']for r in z))
