"""Fit the native channel, then reconstruct placement in each weapon's existing station basis."""
import sys,numpy as np,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
from mathutils.bvhtree import BVHTree
def tree(v,t):return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
plan=json.loads((batch/'Inputs/plan.json').read_text())
files={name(p):p for p in body_files()}
spec={}
for key,P in plan.items():
    st=P['station'];fold=files[st];tag=key.split('_')[-1]
    sg=sense(st);ref=np.array(P['ref'])
    host,t=part(fold,'receiver')
    host=(host-ref)*sg
    # Keep the actual local optical sockets by rebuilding in the donor's coordinate frame.
    anchor=np.array({'RL':[34.10,292.04,69.998],'BL':[33.55,286.85,69.998],'FL':[24.55,307.03,62.006]}[tag])
    if tag=='FL' and st.startswith('A762_1'):anchor[2]+=3.4 if st.endswith('_1') else -3.4
    p,f=get(w/(tag+'_bare.npz'));p-=anchor
    data=np.load(w/(key+'_shell.npz'))
    v,tri=data['p'],data['f'];v0,h=clip(host,t,v.min(0)-4,v.max(0)+4)
    H=tree(v0,h)
    def hit(d):return bool(tree(v+[d,0.,0.],tri).overlap(H))
    lo=P['crest']-.28;hi=P['crest']+.5
    if hit(hi) or not hit(lo):raise RuntimeError(key+' relief')
    for i in range(15):
        mid=.5*(lo+hi)
        if hit(mid):lo=mid
        else:hi=mid
    dx=round(hi+.00026,6)
    v+=np.array([dx,0,0]);p+=np.array([dx,0,0])
    origin=anchor-[dx,0,0]
    # A continuous keyed joint must enter the lower housing, never leave the body floating.
    contacts=len(tree(v,tri).overlap(tree(p,f)));other=len(tree(host,t).overlap(tree(p,f)))
    if not contacts or other or dx>.04:print('ATTEND',key,contacts,other,dx,flush=True)
    pos=(v+origin)*.1;n=data['n'];uv=data['uv']
    with (src/(key+'.bin')).open('wb') as out:
        out.write((json.dumps(dict(vertices=len(pos),triangles=len(tri),uv_sets=1))+'\n').encode())
        for a in [pos.astype('f'),tri.astype('i'),n.astype('f'),uv.astype('f')]:a.tofile(out)
    loc=(ref-origin*sg)@rotation(fold)
    spec[key]=dict(root_mm=loc.round(8).tolist(),datum=origin.tolist(),native_cut=True,body_joint=contacts,body_penetration=other,dx=dx)
(batch/'placements.json').write_text(json.dumps(spec,indent=2))
print('DONE',len(spec))
