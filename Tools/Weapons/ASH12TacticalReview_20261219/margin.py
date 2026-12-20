from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
report={}
for i,n in enumerate(names):
    bare=surface(i,'base');a,t=bare;H=tree(a,t)
    for m in (['main','other','top'] if not i else modes(i)):
        for k in ('RL','BL','FL'):
            p,f=fetch(f'{n}_{m}_{k}');B=tree(p,f)
            row=clearance(B,p,H,a)
            print(n,m,k,row,flush=True);report[f'{n}_{m}_{k}']=row
(out/'glove_margin.json').write_text(json.dumps(report,indent=2))
