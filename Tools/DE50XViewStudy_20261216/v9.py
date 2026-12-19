"""Author a new preview cache with the project's V9 skin and local pose library."""
from pathlib import Path
import os,sys,json
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from scipy.spatial.transform import Rotation as R
root=Path(__file__).resolve().parents[2]
out=root/'Work'/Path(__file__).parent.name
base=root/'SourceAssets/BareSkinV9Rollout_20261017'
sys.path.insert(0,str(base))
from rollout import M4Source,load_snapshot
from transfer import transfer,M4Index,weld
from jc import Rig,Driver,grip_examples,frame_pose
poses=json.loads((base/'ClipsSim2/M1911.json').read_text())
source=load_snapshot(poses['mesh'])
names=poses['bones']
clips={k.rsplit('A_M1911_',1)[-1]:v for k,v in poses['clips'].items() if '/Contact20260913/' in k}
def build():
    master=M4Source()
    surf=transfer(source,M4Index(master))
    X=surf['positions'];T=np.array(source['triangles']);uv=surf['uv0'].copy()
    w,n=weld(X)
    P=np.zeros((n,3)); P[w]=X
    weights=[dict(r) for r in source['weights']]
    for v,row in surf['weights'].items():weights[int(v)]=row
    ww=[None]*n
    for i,row in enumerate(weights):ww[w[i]]=row
    reg=np.zeros(n,int)
    np.maximum.at(reg,w[T].ravel(),np.repeat(surf['region'],3))
    sg=np.sign(np.einsum('ij,ij->',np.cross(X[T[:,1]]-X[T[:,0]],X[T[:,2]]-X[T[:,0]]),np.array(source['normals']).mean(1))) or 1.
    rig=Rig(P,w[T],ww,reg,source['bones'],sg)
    driver=Driver(source['bones'])
    shapes,_=rig.joint_keys(log=lambda *args:None)
    grips,_=grip_examples(rig,driver,shapes,['idle'],dict(clips=clips,bones=names),log=lambda *args:None)
    shapes.update(grips)
    uv[:,:,1]=1-uv[:,:,1]
    faces=w[T]
    if sg>0:faces=faces[:,[0,2,1]];uv=uv[:,[0,2,1]]
    print('V9',P.shape,faces.shape,uv.shape,'keys',len(shapes),sg,flush=True)
    np.savez_compressed(out/'bind.npz',positions=P,faces=faces,uv=uv,sg=sg,reg=reg,weights=np.array(ww,dtype=object),keys=np.array(shapes,dtype=object))
if __name__=='__main__':build()
