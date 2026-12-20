"""Test the complete rail, final emitters and all 5 grip seats against the seven actual moving skin regions."""
from pathlib import Path
import sys,numpy as np,json
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
src,w,batch,base=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:][:4])
def tree(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
def get(file):
    d=np.load(file);return d['p'],d['f']
w=w/'SavedLOD0'
sheets=[get(w/f'plate{n}.npz') for n in range(7)]
ops={'rail':get(w/'rail2.npz')}
for n in ['red1','gold1','light1','angled_foregrip1','canted_foregrip2','prism_handstop0','vertical_foregrip3','tactical_vertical_foregrip3']:
    ops[n]=get(w/f'2_{n}.npz')
objects={n:tree(p,f) for n,(p,f) in ops.items()}
output={}
for stack in range(1,6):
    for ads in (0,1):
        boost=(stack-1)*.25
        axis=np.array([0.,-2.05-.74*boost,3.45+2.90*boost])*(1.-.23*ads)
        phases=np.linspace(0.,1.61,57)
        clashes={}
        for t in phases:
            for j,(p,f) in enumerate(sheets):
                dist=np.sin(np.pi*np.clip((t-.115*j)/.92,0.,1.))**2
                active=tree(p+axis*dist,f)
                for name,T in objects.items():
                    hits=T.overlap(active)
                    if hits:clashes.setdefault(name,[]).append([j+1,round(float(t),5),len(hits)])
        print(stack,ads,'clashes',[(n,len(c)) for n,c in clashes.items()],flush=True)
        output[f'{stack}_ADS{ads}']={'steps':len(phases),'contacts':clashes,'axis_mm':axis.tolist()}
(batch/'saved_motion.json').write_text(json.dumps(output,indent=2))
