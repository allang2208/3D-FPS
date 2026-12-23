"""Fit a right-hand wrap to the supplied Meshy haft at the actual grip station."""
from pathlib import Path
import sys,struct,json,numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from scipy.sparse import csr_matrix
root=Path(sys.argv[1]); base=root/'Master'
with (root/'Original/DoubleAxe.glb').open('rb') as f:
    f.seek(12);size,typ=struct.unpack('<II',f.read(8))
    doc=json.loads(f.read(size));f.read(8);buf=f.read()
def view(i):
    v=doc['bufferViews'][i];s=v.get('byteOffset',0)
    return buf[s:s+v['byteLength']]
for k,j in zip(('BC','N','MR'),(5,6,7)):
    (root/'Maps'/('T_Axe_'+k+'.png')).write_bytes(view(j))
# X is the direction across both blades, Y is the haft pointing toward the cutting head.
raw=np.frombuffer(view(0),'<f4').reshape(-1,3).astype(float)
tri=np.frombuffer(view(4),'<u4').reshape(-1,3)
uv=np.frombuffer(view(3),'<f4').reshape(-1,2).copy()
uv[:,1]=1.-uv[:,1]
norm=np.frombuffer(view(1),'<f4').reshape(-1,3)
scale=238./np.ptp(raw[:,1])
v=(raw-[0,-.325,0])*scale
np.savez_compressed(base/'axe.npz',v=v,t=tri,uv=uv,n=norm)
# Reconstruct the actual handle radius, including winding bands, at 5 mm stations.
stations=np.arange(-39,40,.5)
segments=v[np.vstack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]])]
radii=[]
for h in stations:
    cut=segments[(segments[:,0,1]-h)*(segments[:,1,1]-h)<0]
    a,b=cut[:,0],cut[:,1]
    points=a+((h-a[:,1])/(b[:,1]-a[:,1]))[:,None]*(b-a)
    radii.append(np.percentile(np.linalg.norm(points[:,[0,2]],axis=1),91))
spec=json.loads((base/'bind.json').read_text());names=list(spec)
body=np.load(base/'skin.npz');w=body['W'];verts=body['V'];faces=body['T']
hand=(verts[:,0]<-54)&(verts[:,1]<-51)&(verts[:,2]<61)
# Include interior triangle samples so a broad face cannot bridge through the handle.
F=faces[hand[faces].all(1)]
V=np.vstack([verts[hand],verts[F].mean(1)])
W=np.vstack([w[hand],w[F].mean(1)])
fingers=['thumb','index','middle','ring','pinky']
keys=[f'{digit}_0{i}_r' for digit in fingers for i in range(1,4)]
groups=[names.index(k) for k in keys]
Wd=W[:,groups]
skin=csr_matrix((Wd[:,:,None]*np.c_[V,np.ones(len(V))][:,None,:]).reshape(len(V),-1))
bones=np.array([spec[k][1] for k in keys])
def unit(a):return a/np.linalg.norm(a)
def pose(x,amount=1.):
    C=x[:3];S=unit(np.r_[1.,x[3:5]])
    R=Rotation.from_euler('xyz',x[5:].reshape(15,3)*amount,degrees=True).as_matrix()
    M=np.tile(np.eye(4),(15,1,1))
    M[:,:3,:3]=R
    M[:,:3,3]=bones-np.einsum('ijk,ik->ij',R,bones)
    for i in (1,2):M[i::3]=M[i-1::3]@M[i::3]
    return C,S,M
# Each finger is optimized independently around its own web normal.
start=np.array([[13,12,-6],[-10,20,0],[-25,20,0],
    [19,0,0],[24,1,0],[36,3,0],
    [24,4,0],[28,4,0],[32,3,0],
    [8,4,0],[25,1,0],[40,3,0],
    [-39,4,0],[20,3,0],[34,2,0]],float)
x0=np.r_[-98.,-90.,11.,-.31,.18,start.ravel()]
span=np.tile([28.,13.,13.],(15,1))
span[:3]=[[47,40,41],[21,28,29],[20,24,14]]
span[12:]=[[46,29,27],[33,26,18],[28,18,17]]
std=np.r_[3,3,3,.12,.09,(span*.62).ravel()]
lo=x0-np.r_[6,7,6,.18,.15,span.ravel()]
hi=x0+np.r_[6,7,6,.18,.15,span.ravel()]
pads=[weight>.43 for weight in Wd.T]
def penalty(x):
    C,S,M=pose(x)
    Q=V+skin@(M[:,:3,:]-np.eye(4)[:3]).transpose(0,2,1).reshape(-1,3)
    u=(Q-C)@S
    gap=np.linalg.norm(Q-C-u[:,None]*S,axis=1)-np.interp(u,stations,radii)
    contact=np.array([np.partition(gap[m],3)[:4].mean() for m in pads])
    # Discourage collapsing a finger into its neighbour while wrapping the common axis.
    center=np.array([Q[m].mean(0) for m in pads]).reshape(5,3,3)
    separation=np.linalg.norm(center[1:,None,:,None,:]-center[None,:-1,None,:,:],axis=-1)
    clash=np.concatenate([separation[i,:i+1].ravel() for i in range(4)])
    # Keep joints on their respective sides of the shaft. Avoid the local optimum
    # where a short little finger folds back into the palm instead of wrapping underneath.
    plane=center-C
    off=plane-(plane@S)[...,None]*S
    outline=np.array([[[14,18],[14,7],[12,-3]],
                      [[-10,11],[-13,0],[-6,-10]],
                      [[-11,11],[-13,0],[-6,-10]],
                      [[-10,11],[-13,1],[-8,-9]],
                      [[-5,13],[-11,6],[-12,-3]]])
    sides=(off[:,:,1:]-outline)
    return np.r_[np.minimum(gap-.13,0.)*3.4, (contact-.36)*np.tile([.75,1.3,2.8],5),
                 sides.ravel()*.55,np.minimum(clash-11.5,0.)*1.2,(x-x0)/std*.46]
sol=least_squares(penalty,x0,bounds=(lo,hi),diff_step=1.e-5,max_nfev=65)
x=sol.x
C,S,M=pose(x)
print('Fit',C,S,'shaft diameter',np.median(radii)*2,'curls',x[5:].reshape(15,3).round(1),flush=True)
rec=dict(center=C.tolist(),shaft=S.tolist(),keys=keys,euler=x[5:].reshape(15,3).tolist(),
         scale_cm=scale,station=-.325,length_cm=np.ptp(v[:,1]),blade_width_cm=np.ptp(v[:,0]),diameter_cm=float(2*np.median(radii)))
(base/'grip.json').write_text(json.dumps(rec,indent=2))
