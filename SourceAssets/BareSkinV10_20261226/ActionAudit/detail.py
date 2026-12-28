"""Check remaining inverted facets at peak travel limits."""
from guarded import *
import grip_layers as gl
def detail(k):
    src=D/'fitted'/(k+'.json')
    if not src.exists():src=D/'post'/src.name
    p=load(src)
    rows=[r for rs in p.values() for r in rs if r['total']]
    if not rows:return
    r=max(rows,key=lambda r:r['total'])
    leader=r['leader']
    print(k,leader,r['path'].split('/')[-1],r['total'],r['wr'],r['max'])
    v=compact(k,leader,'lod')
    x=gl.inputs(v,next(t for t in load(D/'grips.json')if t['id']==r['id']))if 'id'in r else v.inputs(Anim(r['path']))
    m,c,d=simulate(v,x,96)
    bad=m['l']+m['r']>0
    if not np.any(bad):return
    x=np.ascontiguousarray(x[bad])
    print('peak',d[bad,1].max(),'region',v.face[c>0,3][:5],'bones',v.m.dom[v.ids[v.face[c>0,:3]]][:3].tolist())
    h=np.load(D/'lod_mask'/(k+'.npy'))
    vv=linked(k,leader,'lod')
    wt=vv.weld[vv.face[:,:3]]
    near=np.isin(wt,np.unique(vv.weld[v.pts[v.face[c>0,:3]]])).any(1)
    h[vv.faceid[near]]+=1
    (D/'diagnostic').mkdir(exist_ok=True)
    np.save(D/'diagnostic'/(k+'.npy'),h)
    v2=compact(k,leader,'lod','diagnostic')
    for inputs in [v,v2]:
        print(inputs.no,[int(simulate(inputs,x,n)[1].sum()) for n in [96,256,512]])
if __name__=='__main__':
    for k in sys.argv[1:]:detail(k)
