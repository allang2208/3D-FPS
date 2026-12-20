"""Compare measured no-grip contact with simple translations. Only shape candidates, no pose saved."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from hands import *
from fitlib import *
H=tree(*geo(0))
skin=[surface(0,'base',k) for k in ['skin','gloves']]
groups=[tree(*fetch('factory_'+k+'_'+t)) for k in ['main','other'] for t in ['RL','BL','FL']]
def report(y,z,x=0):
    B=[tree(p+[x,y,z],f) for p,f in skin]
    arms=[len(h.overlap(H)) for h in B]
    clash=[sum(len(t.overlap(h)) for h in B) for t in groups]
    return dict(rifle=arms,devices=clash)
samples={}
for y in [0,-10,-20,-30,-40,-50,-60,-70,-80]:
    for z in [0,-5,-10,-15,-20]:
        r=report(y,z)
        samples[str((y,z))]=r
        if not any(r['devices']) or z==0:print(y,z,r,flush=True)
(out/'bare_trials.json').write_text(json.dumps(samples,indent=2))
