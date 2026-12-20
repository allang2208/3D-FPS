from pathlib import Path
import numpy as np,sys,json
here=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(here.parent/'M16TacticalReview_20261220'))
from station import body,crop,cn,grips,tags,raw,root
tmp=root/'Work'/here.name
art=Path('F:/FPSGAMEData/ArtProduction')
batch=art/here.name/'Game_R3'
src=batch/'Source'
inp=batch/'Input'
dst=batch/'Release'
jobs=json.loads((batch/'jobs.json').read_text())
def save(f,obj):f.write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding='utf8')
def data(key):
    with (inp/(key+'.bin')).open('rb') as stream:
        n,i=np.fromfile(stream,'i',2);v=np.fromfile(stream,'f',3*n).reshape(-1,3).astype('d');t=np.fromfile(stream,'i',i).reshape(-1,3);m=np.fromfile(stream,'i')
    return v,t,m
M=np.array([[0.,0.,1.],[0.,1.,0.],[-1.,0.,0.]])
def offset(k,tag):return np.array([-.03821,445.,(56.5 if k else 63.2)-.02])-M@np.array([22.937,{'RL':319.7367,'BL':312.4774,'FL':319.0261}[tag],76.0058 if tag=='FL' else 75.9994])
def device(k,tag):
    v,t,m=data(tag+str(k));return v@M.T+offset(k,tag),t,m
def mesh_write(path,v,t,no,uv):
    with path.open('wb') as h:
        h.write((json.dumps(dict(vertices=len(v),triangles=len(t),uv_sets=1))+'\n').encode())
        for part in [v.astype('f')*.1,t.astype('i'),no.astype('f'),uv.astype('f')]:part.tofile(h)
def island(v,t):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    q,i=np.unique(np.round(v,3),axis=0,return_inverse=True)
    ids=i.reshape(-1)[t]
    adj=coo_matrix((np.ones(len(ids)*3),(ids.flatten(),ids[:,[1,2,0]].reshape(-1))),shape=(len(q),len(q)))
    n,c=connected_components(adj,directed=False)
    return c[ids[:,0]]
