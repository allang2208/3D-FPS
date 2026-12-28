"""Build the combat subset around a single R15 suspension. Preserve original R11."""
from pathlib import Path
import json,os,numpy as np
base=Path(os.environ['AF_BASE'])
out=Path(os.environ['TIDE3'])
def source(s):return json.loads((base/s).read_bytes())
d=source('Garments/R11/Game/WhiteDragon.json')
r=source('Garments/R15/Game/Traveler.json')
def sections(d):
    start=0
    for name,n in d['sections']:
        yield name,start,n
        start+=n
bag={name for name,s,n in sections(r) if r['slots'][s]==3}
bag.update(['Saddlebag_hide','Bag_flap_hide','Pouch_ear_hide'])
keep=[];labels=[];removed=set()
for k,s,m in sections(d):
    if k in bag:
        removed.add(k);continue
    keep+=range(s,s+m);labels.append([k,m])
tri=np.array(d['triangles'])[keep]
ids,inv=np.unique(tri.ravel(),return_inverse=True)
g={k:[d[k][i] for i in ids]for k in ['positions','weights','normals','uv']}
g.update(bones=d['bones'],triangles=inv.reshape(-1,3).tolist(),slots=np.array(d['slots'])[keep].tolist(),sections=labels)
(out/'Game/TideArmor.json').write_text(json.dumps(g,separators=(',',':')),encoding='utf8')
manifest=dict(action=source('Tideline/R2/action.json'),sources=['Garments/R15','Heads/R14','Garments/R11','Heads/R2'],
    suspension='Garments/R15, slot 3, same inertia and anchor state',excluded=sorted(removed),triangles=len(tri),
    notes='Single body and head pose source. Local centimetres, Z up. Unmodified 60 Hz motion.',
    phases={'Still':0,'Boat':21,'Pin':48,'Scale':55,'Zenith':94,'Horns':103,'Veil':113,'Eyes':119,'Plant':137,'Guard':168},
    form='White Dragon',authoring_version='R3')
(out/'Tide.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print('TideArmor',len(tri),len(ids),'deleted duplicate suspension',sorted(removed))
