from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from core import *
from mathutils.bvhtree import BVHTree
def tree(x,t):return BVHTree.FromPolygons(x.tolist(),t.tolist(),all_triangles=True)
def filtered(P,F,Q,G,pairs):
    if not pairs:return []
    idx,j=np.array(pairs).T
    d=np.linalg.norm(P[F[idx]][:,:,None,:]-Q[G[j]][:,None,:,:],axis=-1).min(axis=(1,2))
    return np.column_stack([idx,j])[d>0.005].tolist()
def chk(n,tag):
    d=work/n
    P=np.load(w/f'{n}_{tag}.npz')
    sc=int(P['sc']);g=np.load(w/f'grip_{n}_{sc}.npz')
    v,t=g['p'],g['f'];G=tree(v,t)
    gp,gf=raw(d/'grip.bin')
    original=tree(gp,gf)
    V,F=trim(*raw(d/'body.bin'),v.min(0)-120,v.max(0)+95)
    B=tree(V,F)
    res=dict(grip_skin=None,source_grip_body=len(original.overlap(B)),grip_body=len(G.overlap(B)))
    # Detect any new folds. Interior trim pieces on the original model are allowed to meet.
    for kind in ['gloves','skin']:
        h=Hand(n,kind);p=P[kind];f=h.f
        q=tree(p,f)
        groups=h.faces()
        r={};r['grip']=len(q.overlap(G));r['body']=len(q.overlap(B))
        r['nearest']=float(min(G.find_nearest(a)[3] for a in p.tolist()))
        r['digits']={};r['other']={}
        me=[(p1,p2) for p1,p2 in q.overlap(q) if p1<p2]
        hits=filtered(p,f,p,f,me)
        for a,b in hits:
            k,j=names[groups[a]],names[groups[b]]
            keys=sorted([k.split('_')[0],j.split('_')[0]])
            ref=r['digits'] if keys[0]!=keys[1] and 'hand' not in keys else r['other']
            key='-'.join(keys)
            ref[key]=ref.get(key,0)+1
        r['joint_hits']=len(hits)
        if r['grip']:
            ids=[a for a,b in q.overlap(G)]
            r['where']={names[j]:int((groups[ids]==j).sum()) for j in np.unique(groups[ids])}
        res[kind]=r
        np.savez(w/(n+'_'+tag+'_'+kind+'_hits.npz'),hits=np.array(hits))
        print(n,tag,kind,'G/B',r['grip'],r['body'],r.get('where',''),'near',round(r['nearest'],3),'self',r['digits'],r['other'])
    print('seat',res['source_grip_body'],res['grip_body'])
    (w/f'{n}_{tag}.json').write_text(json.dumps(res,indent=2))
if __name__=='__main__':
    for v in sys.argv[sys.argv.index('--')+1:]:
        n,tag=v.split(':');chk(n,tag)
