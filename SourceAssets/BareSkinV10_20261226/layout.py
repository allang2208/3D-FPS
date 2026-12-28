from meshio10 import *
from scipy.spatial import cKDTree
d=load(W/'inventory.json')
a=Mesh(next(iter(d)));tree=cKDTree(a.uv.reshape(-1,2))
act={n for n in a.names[np.unique(a.v['bone'][a.v['w']>0])]}
for k,v in d.items():
    x=Mesh(k);ss=x.uv.reshape(-1,2)
    v['fraction']=float((tree.query(ss[::13])[0]<2e-5).mean())
    used={n for n in x.names[np.unique(x.v['bone'][x.v['w']>0])]}
    v['sides']=sorted(set(n[-1] for n in used if n.startswith('hand_')))
    need={n for n in act if n[-1] in v['sides'] or not n.endswith(('_r','_l'))}
    both=need&set(x.bones)
    v['missing']=sorted(need-set(x.bones))
    v['bind_delta']=max(float(np.linalg.norm(np.array(x.bones[b]['t'])-a.bones[b]['t'])) for b in both)
    v['bind_angle']=max(float(2*np.degrees(np.arccos(np.clip(abs(np.dot(x.bones[b]['q'],a.bones[b]['q'])),0,1)))) for b in both)
    if v['fraction']<.98 or not v['sides'] or v['missing']:print(k,v['pk'].split('/')[-1],round(v['fraction'],3),round(v['bind_delta'],4),round(v['bind_angle'],3),len(v['missing']),v['sides'])
save(W/'layout.json',d)
