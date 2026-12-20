import sys,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from fitlib import *
from hands import *
result={}
for i,n in enumerate(names):
    H={g:[tree(*surface(i,g,x)) for x in ['skin','gloves']] for g in hands}
    r={}
    for s in [1,2]:
        for k in kinds:
            p,t=unit(i,s,k);tree0=tree(p,t)
            row={g:[len(z.overlap(tree0)) for z in H[g]] for g in hands}
            if i>0:
                V,T=fetch(f'{i}_'+('flashlight' if k=='light' else 'laser')+f'_side{s}')
                q=tree(V,T);row['side']={g:[len(z.overlap(q)) for z in H[g]] for g in hands}
            r[k+str(s)]=row
            print(n,k,s,str({g:a for g,a in row.items() if g!='side' and any(a)}),'rail',{g:a for g,a in row.get('side',{}).items() if any(a)},flush=True)
    result[n]=r
(out/'support_hand.json').write_text(json.dumps(result,indent=2))
