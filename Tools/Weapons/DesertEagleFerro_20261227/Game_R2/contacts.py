from pathlib import Path
import sys,bpy,numpy as np,itertools
sys.path.insert(0,str(Path(__file__).parent))
from env import *
a=attach(True)
from collections import Counter
result={}
dev={k:a.bvh([o],k not in a.order['optic']) for k,o in a.fixtures.items()}
for category in ['optic','tactical','muzzle']:
    for k in a.order[category]:
        a.setmode(**{category:k})
        o=a.fixtures[k]
        dev[k]=a.bvh([o],category!='optic')
        tree=a.bvh(a.objects)
        z=Counter(tree[1][i] for i,j in tree[0].overlap(dev[k][0]))
        o=a.fixtures[k]
        ids=set(j for i,j in tree[0].overlap(dev[k][0]))
        parts={}
        for i,group in enumerate(islands(o)):
            if not any(f.index in ids for f in group):continue
            vs=np.array([v[:] for f in group for v in [o.matrix_world@o.data.vertices[l].co for l in f.vertices]])*1000
            parts[i]=[len(group),vs.min(0).round(3).tolist(),vs.max(0).round(3).tolist()]
        print('FIT',k,z.most_common(4),list(parts)[:12],flush=True)
        result[k]=dict(contacts=z,parts=parts)
(out/'intersections.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))

direction={'iron':(a.eye,(a.front-a.rear).normalized())}
for category in ['optic','tactical']:
    for k in a.order[category]:
        a.setmode(**{category:k})
        p,d=a.axis(k)
        direction[k]=(p-330*d if category=='optic' else p,d)
sets={};combos=[];pairs={}
for i,t,m in itertools.product([None]+a.order['optic'],[None]+a.order['tactical'],[None]+a.order['muzzle']):
    state=(bool(i),bool(t),bool(m))
    if state not in sets:
        a.setmode(i,t,m);sets[state]=a.bvh(a.objects)
    equipped=[k for k in [i,t,m] if k];issues=[]
    for k,h in itertools.combinations(equipped,2):
        if (k,h) not in pairs:pairs[k,h]=bool(dev[k][0].overlap(dev[h][0]))
        if pairs[k,h]:issues.append('mesh:'+k+'+'+h)
    for k in [i or 'iron']+([t] if t else []):
        p,d=direction[k];hit=a.case(sets[state],p,d)
        if hit and (k!='iron' or 'sight' not in hit[0].lower() and 'blade' not in hit[0].lower()):issues.append(k+' -> '+hit[0])
        for v in equipped:
            if v==k and k in a.order['tactical']:continue
            if a.case(dev[v],p,d):issues.append(k+'->'+v)
    combos.append([i or 'iron',t,m,issues])
print('MATRIX',len(combos),Counter(k for c in combos for k in c[3]))
(out/'matrix.json').write_text(json.dumps(combos,indent=2))
