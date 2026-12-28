"""Reusable garment surface tools, native skin and triangle-corner export."""
from pathlib import Path
import os,json,sys
import numpy as np
from scipy.ndimage import map_coordinates
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loom import unit,root,a,g,mm,output
sys.path.insert(0,str(Path(os.environ['GARMENTLAB'])/'apps/RobustWeightTransfer-1.2.0/robust_weight_transfer'))
import weighttransfer as rwt
if not rwt.available():raise RuntimeError(rwt.load_error)
rig=json.loads((a/'rig.json').read_bytes())
bones=[i['name'] for i in rig['bones']]
meta=json.loads((a/'measure.json').read_bytes());form=np.load(a/'form.npz')
rw,rh,rim,zc=meta['visor'];channels=meta['neck_bones']
chart={'Crown':(18,18,2010,1270),'Gorget':(18,1330,2010,698)}
rigid=np.array([0,0,0,1.])
def fade(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def normgrid(p,reverse=False):
    return unit(np.cross(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1),np.gradient(p,axis=0)))*(-1 if reverse else 1)
def sample(p,n,m):
    coords=np.meshgrid(np.linspace(0,len(p)-1,n),np.linspace(3,p.shape[1]+3,m,endpoint=False),indexing='ij')
    ext=np.pad(p,((0,0),(3,3),(0,0)),mode='wrap')
    return np.stack([map_coordinates(u,coords,order=3,mode='nearest')for u in ext.transpose(2,0,1)],-1)
def ring(p):return np.concatenate([p,p[:,:1]],1)
def faces(r,c,closed=True):
    row=np.arange((r-1)*c).reshape(r-1,c);adj=np.roll(row,-1,1)
    if not closed:row,adj=row[:,:-1],adj[:,:-1]
    return np.stack([np.stack([row,adj,adj+c],2),np.stack([row,adj+c,row+c],2)],-2).reshape(-1,3).astype('i')
def transfer(label,pts,nn,tris,dist):
    sv=form['v'];sn=form['n'];tri=form['t'][:,::-1].copy();weights=form['w']
    # Donor data contains only the skin section, with facial weights mapped to the skull.
    ok,match=rwt.find_matches_closest_surface(sv,tri,sn,pts,nn,weights,dist*dist,84.,False)
    if not ok.any():raise RuntimeError(label+' missing native anchors')
    mix=rwt.inpaint(pts,tris.astype('i'),match,ok,False) if not ok.all() else match
    mix=np.maximum(np.nan_to_num(mix),0)
    result=dict(surface=int(ok.sum()),inpaint=int((~ok).sum()))
    mix[mix.sum(1)<.0001]=rigid
    return mix/mix.sum(1,keepdims=True),result
class Parts:
    def __init__(self):
        self.offset=0;self.v=[];self.n=[];self.uv=[];self.tri=[];self.weights=[];self.slots=[];self.parts=[]
    def add(self,label,p,n,uv,t,w,slot):
        p=np.asarray(p).reshape(-1,3);n=unit(np.asarray(n).reshape(-1,3))
        uv=np.asarray(uv).reshape(-1,2)
        t=np.asarray(t,dtype=np.int32).reshape(-1,3)
        w=np.asarray(w)
        if w.ndim==1:w=np.broadcast_to(w,(len(p),4))
        self.v.append(p);self.n.append(n);self.uv.append(uv);self.tri.append(t+self.offset)
        self.weights.append(w.reshape(len(p),4));self.slots.extend([slot]*len(t));self.offset+=len(p)
        self.parts.append([label,len(t)])
    def export(self,key,stats):
        w=np.vstack(self.weights);links=[bones.index(k)for k in channels]
        keep=w>.0005
        norm=np.sum(w*keep,axis=1)
        weights=[[[links[i],float(row[i]/total)] for i in np.where(mask)[0]] for row,mask,total in zip(w,keep,norm)]
        data=dict(positions=np.vstack(self.v).round(6).tolist(),uv=np.vstack(self.uv).round(7).tolist(),
                  normals=np.vstack(self.n).round(7).tolist(),triangles=np.vstack(self.tri)[:,::-1].tolist(),
                  slots=self.slots,bones=bones,weights=weights,sections=self.parts)
        (g/(key+'.json')).write_text(json.dumps(data,separators=(',',':')))
        summary=dict(vertices=self.offset,source_triangles=len(self.slots),parts=self.parts,transfer=stats)
        (a/(key+'_binding.json')).write_text(json.dumps(summary,indent=2))
        print(key,summary)
