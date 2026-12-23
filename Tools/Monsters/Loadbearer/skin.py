"""Author the support-pose rig in centimetres. Keep UV seams split only on face corners."""
from pathlib import Path
import hashlib
from PIL import Image
import io
import json,struct,sys
root=Path(sys.argv[1]); source=root/'Original/Loadbearer.glb'
f=source.open('rb'); f.seek(12); n,t=struct.unpack('II',f.read(8));d=json.loads(f.read(n));f.read(8);buf=f.read()
import numpy as np
from scipy.sparse import csr_matrix,csgraph
def chunk(i):
 v=d['bufferViews'][i];s=v.get('byteOffset',0);return buf[s:s+v['byteLength']]
assert len(d['meshes'])==1 and d['nodes'][0].get('rotation') is None
P=np.frombuffer(chunk(0),np.float32).reshape(-1,3).astype(float)
p=P[:,[0,2,1]]*[1,-1,1]; p[:,2]-=p[:,2].min();p*=460/p[:,2].max()
tri=np.frombuffer(chunk(3),np.uint32 if d['accessors'][3]['componentType']==5125 else np.uint16).reshape(-1,3)
V,iv,idx=np.unique(np.round(p,4),axis=0,return_index=True,return_inverse=True)
idx=idx.reshape(-1);T=idx[tri];e=np.vstack([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]])
G=csr_matrix((np.ones(len(e)),(e[:,0],e[:,1])),shape=(len(V),len(V)));G=G+G.T;G.data[:]=1
def components(m):
 n,l=csgraph.connected_components(G[m][:,m]);ids=np.flatnonzero(m);return [ids[l==i] for i in np.argsort(-np.bincount(l))]
X,Y,Z=V.T

from scipy.sparse import diags

assert hashlib.sha256(source.read_bytes()).hexdigest()=='ec5eb68fe3d0ee31a7c416b24b45a309aefe78a7bfa80738bc297349cd3ac630'
for i,suffix in [(5,'BC'),(4,'N'),(6,'ORM')]:
    data=chunk(i)
    assert Image.open(io.BytesIO(data)).size==(4096,4096)
    (root/'Maps'/('T_LB_'+suffix+'.png')).write_bytes(data)
bones={}
def bone(name,parent,start,end):
    assert parent is None or parent in bones
    bones[name]=(parent,start,end)
def chain(parent,points,names):
    for a,b,k in zip(points,points[1:],names):
        bone(k,parent,a,b)
        parent=k
# The ground pivot is midway between the planted fingertips and rear heel.
bone('root',None,(0,-15,0),(0,-15,16))
chain('root',[(-8,55,143),(-9,37,175),(-10,4,205),(-12,-52,226),(-14,-89,218),(-14,-128,210)],
      ['pelvis','spine','chest','neck','head'])
bone('stele','chest',(-4,22,259),(35,125,454))
bone('crown','stele',(35,125,454),(39,130,462))
chain('pelvis',[(-6,8,150),(-6,4,92),(-4,10,30)],['apron_01','apron_02'])
chain('chest',[(77,23,205),(99,17,161),(108,13,109),(111,7,55),(115,0,10),(133,-76,6)],
      ['chain_01','chain_02','chain_03','chain_04','chain_05'])
# CMC/MCP, two interphalangeal hinges and distal pads, fitted separately on the two hands.
digits={
 'r':[
 [(-85,-89,39),(-78,-92,26),(-72,-96,14),(-68,-101,2)],
 [(-87,-115,33),(-82,-126,20),(-80,-130,11),(-79,-131,2)],
 [(-99,-117,31),(-98,-128,19),(-97,-132,10),(-96,-133,2)],
 [(-110,-113,28),(-111,-122,17),(-113,-126,9),(-114,-127,2)],
 [(-116,-99,27),(-119,-103,16),(-121,-105,9),(-122,-106,2)]],
 'l':[
 [(66,-93,50),(58,-95,39),(52,-98,28),(51,-99,16)],
 [(74,-113,43),(71,-122,29),(69,-125,15),(68,-126,2)],
 [(85,-113,42),(86,-122,28),(86,-125,14),(86,-125,2)],
 [(95,-108,39),(98,-115,26),(100,-117,13),(100,-117,2)],
 [(96,-95,38),(101,-98,25),(102,-98,13),(101,-97,2)]]}
for s,arm,leg,grip in [
 ('r',[(-72,-31,219),(-105,-27,149),(-100,-84,54),(-99,-111,30)],
      [(-37,52,143),(-54,-3,83),(-51,4,24),(-45,-35,11),(-41,-54,9)],(-97,-106,16)),
 ('l',[(52,-29,217),(85,-37,151),(78,-93,59),(84,-109,39)],
      [(22,62,143),(46,44,79),(36,85,24),(49,55,11),(55,35,9)],(83,-101,24))]:
    bone('clavicle_'+s,'chest',(-11,-25,222),arm[0])
    chain('clavicle_'+s,arm,[a+'_'+s for a in ('upperarm','lowerarm','hand')])
    chain('pelvis',leg,[a+'_'+s for a in ('thigh','calf','foot','ball')])
    bone('grip_'+s,'hand_'+s,grip,(grip[0]+12,grip[1],grip[2]))
    for finger,points in zip(['thumb','index','middle','ring','pinky'],digits[s]):
        chain('hand_'+s,points,[f'{finger}_0{i}_{s}' for i in range(1,4)])
# Chain attachment is on the cuff. Preserve the link lengths in animation.
bones['chain_01']=('upperarm_l',*bones['chain_01'][1:])
names=list(bones)
W=np.zeros((len(V),len(names)),np.float64)
def dist(k):
    _,a,b=bones[k]
    v=np.subtract(b,a)
    return np.linalg.norm(V-a-np.clip((V-a)@v/(v@v),0,1)[:,None]*v,axis=1)
def assign(mask,probes,falloff):
    scores=np.array([dist(k)[mask]**2-r**2 for k,r in probes]).T
    scores-=scores.min(1,keepdims=True)
    weights=np.exp(-scores/(falloff**2))
    W[mask]=0
    W[np.ix_(mask,[names.index(k) for k,r in probes])]=weights/weights.sum(1,keepdims=True)
def pin(m,k):
    W[m]=0
    W[m,names.index(k)]=1
def part(mask,point):
    groups=components(mask)
    return min(groups,key=lambda g:np.linalg.norm(V[g]-point,axis=1).min())
def mask_of(ids):
    m=np.zeros(len(V),bool); m[ids]=True
    return m
axial=[('pelvis',35),('spine',40),('chest',40),('neck',26),('head',24)]
limbs=[(a+'_'+s,r) for s in ('l','r') for a,r in zip(('clavicle','upperarm','lowerarm','hand','thigh','calf','foot','ball'),(20,24,20,16,28,19,16,12))]
assign(Z>=0,axial+limbs,18)
pin((Z>172)&(Y<-91)&(abs(X+14)<30),'head')
pin((Z>119)&(Z<190)&(Y<-93)&(abs(X)<18),'head')
stone=(Z>287)|((Z>246-.38*Y)&(Y>-40)&(abs(X-(Z-292)*.19)<54))
pin((Z>238)&(Y>8)&(abs(X)<72),'chest')
pin(stone,'stele')
# Identify connected regions below natural cuts before diffusion. Avoid arm to skirt and chain bleed.
finger_masks={}
for s,sign in [('l',1),('r',-1)]:
    arm=mask_of(part((Z<181)&(sign*X>31)&(Y<-5),bones['hand_'+s][1]))
    assign(arm,[(a+'_'+s,r) for a,r in [('upperarm',22),('lowerarm',20),('hand',19)]],15)
    palm=arm&(Z<(58 if s=='l' else 52))&(Y<-68)
    pin(palm,'hand_'+s)
    # Each bent finger has its own arc-length coordinate, with no Euclidean smoothing across air.
    fs=['thumb','index','middle','ring','pinky']
    ids=np.flatnonzero(palm)
    pts=V[ids]
    lanes=[];arcs=[];rad=[]
    for finger,points in zip(fs,digits[s]):
        spans=np.diff(points,axis=0)
        lengths=np.linalg.norm(spans,axis=1)
        lengths=np.r_[0,lengths.cumsum()]
        t=np.clip(((pts[:,None,:]-points[:-1])*spans).sum(2)/(spans*spans).sum(1),0,1)
        closest=points[:-1]+t[:,:,None]*spans
        err=np.linalg.norm(closest-pts[:,None,:],axis=2)
        j=err.argmin(1)
        u=t[np.arange(len(j)),j]+j
        ahead=(pts-points[0])@spans[0]/(spans[0]@spans[0])
        u=np.where((j==0)&(ahead<0),ahead,u)
        arcs.append(u)
        lanes.append(err.min(1))
    owner=np.argmin(lanes,axis=0)
    for j,finger in enumerate(fs):
        m=(owner==j)&(arcs[j]>-.4)&(lanes[j]<11)
        sub=ids[m];u=arcs[j][m]
        W[sub]=0
        low=np.floor(u+.5).astype(int)
        alpha=(u+.5-low);alpha=alpha*alpha*(3-2*alpha)
        b=[names.index('hand_'+s)]+[names.index(f'{finger}_0{i}_{s}') for i in range(1,4)]
        W[sub,np.take(b,low,mode='clip')]=1-alpha
        W[sub,np.take(b,low+1,mode='clip')]+=alpha
        finger_masks[finger+'_'+s]=sub
    foot=mask_of(part(Z<72,bones['foot_'+s][1]))
    assign(foot,[(a+'_'+s,r) for a,r in [('calf',14),('foot',16),('ball',12)]],12)
    pin(foot&(Z>49),'calf_'+s)
    pin(foot&(Z<16)&(Y>(-19 if s=='r' else 64)),'foot_'+s)
flap=mask_of(part(Z<80,(-4,10,30)))
pin((Z>62)&(Z<105)&(Y>87)&(X<25),'pelvis')
pin((Z>195)&(Z<246)&(Y<-66)&(Y>-85)&(abs(X+12)<21),'neck')
pin((Y>-51)&(Y<-7)&(Z>211)&(Z<242)&(X<-52)&(X>-70),'clavicle_r')
pin((Y>-51)&(Y<-7)&(Z>211)&(Z<242)&(X>32)&(X<50),'clavicle_l')
assign(flap,[('apron_01',8),('apron_02',9)],13)
assign((abs(X+6)<28)&(Y<27)&(Y>-27)&(Z>86)&(Z<152),[('apron_01',10),('pelvis',16),('apron_02',8)],17)
link=mask_of(part((X>72)&(Z<196)&((Y>-11)|(Z<33)),(111,10,65)))
assign(link,[('chain_0'+str(i),7) for i in range(1,6)],10)
# Surface-only diffusion. Keep distal pads isolated even at fused webs.
lap=diags(1/np.maximum(1,G.sum(1).A1))@G
relax=np.where((Z<48)&(Y<-60),.052,.68)
relax[link]=.21
relax[(Z<12)&(Y>-65)]=.04
relax[(Z>75)&(Z<106)&(abs(X)<40)]=.93
relax[stone&(Z>282)]=0
for i in range(11):
    W+=relax[:,None]*(lap@W-W)
for finger,sub in finger_masks.items():
    pick=[names.index(k) for k in names if k.startswith(finger[:-2]+'_') and k.endswith(finger[-2:])]
    mask=(W[sub][:,pick].sum(1)>.34)
    wrong=[i for i,k in enumerate(names) if k.split('_')[0] in fs and i not in pick]
    W[np.ix_(sub[mask],wrong)]=0
# Detached remesh slivers inherit the closest continuous patch.
from scipy.spatial import cKDTree
main=mask_of(components(Z>=0)[0])
W[~main]=W[main][cKDTree(V[main]).query(V[~main])[1]]
W[W<.012]=0
np.put_along_axis(W,np.argsort(-W)[:,4:],0,axis=1)
W/=W.sum(1,keepdims=True)
counts={k:int((W[:,i]>.5).sum()) for i,k in enumerate(names)}
assert np.isfinite(W).all() and all(counts[k]>=6 for k in names if k.split('_')[0] in fs),counts
print(counts)
# Keep original per-loop UV and normals. Drop only zero area triangles.
# Remove double surfaces and collapsed triangles from the source remesh without decimating the silhouette.
_,first=np.unique(np.sort(T,axis=1),axis=0,return_index=True)
good=np.zeros(len(T),bool)
good[first]=True
good &= np.linalg.norm(np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]),axis=1)>.001
uv=np.frombuffer(chunk(2),np.float32).reshape(-1,2).copy()
uv[:,1]=1-uv[:,1]
N=np.frombuffer(chunk(1),np.float32).reshape(-1,3)[:,[0,2,1]]*[1,-1,1]
offset=np.array((0,15,0))
spec={k:[parent,(a+offset).tolist(),(b+offset).tolist()] for k,(parent,a,b) in bones.items()}
np.savez_compressed(root/'Master/skin.npz',V=V+offset,T=T[good],W=W,uv=uv[tri[good]],norm=N[tri[good]])
(root/'Master/bind.json').write_text(json.dumps(spec,indent=1))
(root/'Receipts/skin.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),dominant=counts,links=len(V[link]),triangles=int(good.sum()),bones=len(names),height=float(Z.max()),max_influences=int(np.max((W>0).sum(1)))),indent=2))
