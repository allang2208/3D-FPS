"""Check the fitted skin, complete glove and the six simultaneous obstacle envelopes in the shared rear-sight frame."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
from mathutils.bvhtree import BVHTree
def tree(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
def near(A,p):return min(A.find_nearest(x)[3] for x in p.tolist())
if __name__=='__main__':
    H=tree(*ref(0,'receiver'))
    items={}
    for s in ('main','other'):
        for k in tags.values():
            v,t=get(old/f'factory_{s}_{k}.npz')
            items[s+'_'+k]=tree(v,t)
    labels=sys.argv[sys.argv.index('--')+6:]
    for name0 in labels or ['old','tight0','tight1','tight2']:
        for kind in ['skin','gloves']:
            p,t=get(w/f'{name0}_{kind}.npz');B=tree(p,t)
            hits=B.overlap(H)
            print(name0,kind,'stock',len(hits),'devices',sum(len(B.overlap(x)) for x in items.values()),'gap to stock',round(near(H,p),3),'min to module',round(min(near(x,p) for x in items.values()),3),flush=True)
