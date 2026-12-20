from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from kin import *
from mathutils.bvhtree import BVHTree
def tree(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
def plate(n,T,report,G=None,keep=False):
    k=plan[n]['grip']
    if not G:G=tree(*shape_in_frame(n))
    R,t=grip_frame(n)
    v,b=raw(old/n/'body.bin')
    v,b=trim((v-t)@R,b,[-82,47,-165],[177,289,69]);F=tree(v,b)
    shot={}
    for part in ['gloves','skin']:
        h=Hand(n,part);p=h.skin(T);faces=h.f
        A=tree(p,faces);group=h.faces()
        hits=A.overlap(G);body=A.overlap(F)
        def named(hits):
            c=[group[j] for j,_ in hits]
            return {str(names[i]):c.count(i) for i in set(c)}
        # Split-finger conflicts only (same digit seams and material trim are not separate digits).
        groups=np.array([digits.index(name.split('_')[0]) if name!='hand_l' else -1 for name in names])[group]
        own=[(a,b) for a,b in A.overlap(A) if a<b and groups[a]>=0 and groups[b]>=0 and groups[a]!=groups[b] and not set(faces[a])&set(faces[b])]
        near={d:round(float(min(G.find_nearest(z)[3] for z in p[np.isin(h.group,chains[j])].tolist())),3) for j,d in enumerate(digits)}
        shot[part]=dict(grip=len(hits),gun=len(body),self=len(own),selfpairs=sorted(set(names[group[a]]+'-'+names[group[b]] for a,b in own)),grip_area=named(hits),gun_area=named(body),near=near)
    print(n,' '.join(f"{k}:{s['grip']}/{s['gun']}/{s['self']}" for k,s in shot.items()),flush=True)
    report[n]=shot
if __name__=='__main__':
    table={};done={}
    for n,case in plan.items():
        if n not in (sys.argv[sys.argv.index('--')+1:] or list(plan)):continue
        fn=tmp/(n+'_held.npz')
        T=np.load(fn)['T'] if fn.is_file() else orient(n)
        plate(n,T,table)
        save(tmp/'seat.json',table)
