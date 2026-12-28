"""R8 vs R9 fit, source integrity and distance mesh records using original rig and pose sources."""
from pathlib import Path
import runpy,os,json,hashlib,numpy as np
kit=Path(__file__).resolve().parents[1]
root=Path(os.environ['DN_WORK']);prev=root.parent/globals().get('prior_edition','R8')
review=Path(os.environ['AF_REVIEW'])
runpy.run_path(str(kit/'Contour/measure.py'),init_globals={'baseline':prev.name})
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
m=read(review/'measurements.json')
proof={'boots':m[prev.name]['boots']==m[root.name]['boots'],'maps':{},'unchanged':{},'poses':{},'levels':[]}
for f in (prev/'Game').glob('*.png'):
    if not f.name.startswith('Cloth_'):proof['maps'][f.name]=sha(f)==sha(root/'Game'/f.name)
for f in ['motion.json','rig.json','form.npz']:
    proof['unchanged'][f]=sha(prev/'Author'/f)==sha(root/'Author'/f)
for k,v in read(root/'Author/motion.json')['clips'].items():
    f=Path(os.environ['AF_BASE']).parents[1]/'Content'/(v['source'][6:]+'.uasset')
    proof['poses'][k]=f.is_file() and sha(f)==v['sha256']
for suffix in ('','_LOD1','_LOD2'):
    d=read(root/'Game'/('WhiteDragon'+suffix+'.json'))
    t=np.array(d['triangles']);v=np.array(d['positions']);slots=np.array(d['slots'])
    e=np.sort(np.vstack([t[:,[0,1]],t[:,[1,2]],t[:,[0,2]]]),axis=1)
    _,freq=np.unique(e,return_counts=True,axis=0)
    area=np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1)
    levels=dict(vertices=len(v),tris=len(t),slot_triangles=np.bincount(slots).tolist(),overfull_edges=int(np.sum(freq>2)),
                zero_area=int(np.sum(area<1.e-9)),max_bones=max(map(len,d['weights'])))
    proof['levels'].append(levels)
    print('Level',levels)
    del d
proof['hem_profile']={}
for label,start in [('Tunic',38),('Coat',51)]:
    low=np.load(root/'Author/tailored.npz')[label]
    old=np.load(prev/'Author/tailored.npz')[label]
    proof['hem_profile'][label]=dict(unchanged_above_cut=bool(np.allclose(low[:start],old[:start])),z_min_cm=float(low[-1,:,2].min()),
        leading_cm=float(low[-1,0,2]),previous_leading_cm=float(old[-1,0,2]))
(review/'fit.json').write_text(json.dumps(proof,indent=2))
print('Original inputs',proof['unchanged'],proof['poses'],'unmodified maps',sum(proof['maps'].values()),len(proof['maps']))
if not (proof['boots'] and all(proof['maps'].values()) and all(proof['unchanged'].values())):raise RuntimeError('Unexpected R8 input change')
