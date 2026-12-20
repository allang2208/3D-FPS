"""Inspect the nominal pads against the receiver separately from the devices."""
import sys,numpy as np,json
from pathlib import Path
from mathutils.bvhtree import BVHTree
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
out,w,base=map(Path,sys.argv[sys.argv.index('--')+1:][:3])
def mesh(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
rows={}
for i,k in enumerate(['proxy','pads']):
    a,b=raw(source(base,i,1)/'receiver.bin')
    host=mesh(a,b);geo=np.load(w/(k+'.npz'))
    for sign in [1,-1]:
        p,t=geo['p'],geo['f'];t=t[((p[t,0]-.56)*sign>0).all(1)]
        def evaluate(d):return len(host.overlap(mesh(p-[sign*d,0.,0.],t)))
        report=dict(current=evaluate(0.),inward_0p001=evaluate(.001),outward_0p001=evaluate(-.001))
        print(k,sign,report)
        rows[k+'_'+str(sign)]=report
(out/'support.json').write_text(json.dumps(rows,indent=2))
