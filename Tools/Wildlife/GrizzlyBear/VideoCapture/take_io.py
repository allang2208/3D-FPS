"""Read an MCA V2 prediction back into the grizzly's bind-aligned local space."""
from pathlib import Path
import sys,json,re
import numpy as np
from scipy.spatial.transform import Rotation, Slerp
from scipy.ndimage import gaussian_filter1d, median_filter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prepare_gaits import Bear,PAWS,ROOT,vec
TAKES=('Fall','Stun','Hit','Death')


def read(raw, name, bear):
    path=raw/(name+'.bvh')
    header=path.read_text(encoding='utf-8').split('MOTION')[0]
    nodes=re.findall(r'(?:ROOT|JOINT)\s+(\S+)',header)
    rig=list(bear.names)
    rig[ROOT]='Body'
    if sorted(nodes)!=sorted(rig):
        raise ValueError(f'Missing joints on {name}: {set(rig)-set(nodes)}')
    pred=np.load(raw/(name+'_rot6d_pred.npy'))[:,[nodes.index(k) for k in rig]].astype(float)
    # Exact 6D convention of the installed node, basis vectors are rows.
    x=vec(pred[...,:3])
    z=vec(np.cross(x,pred[...,3:]))
    y=np.cross(z,x)
    local=np.tile(np.eye(4),(len(pred),len(rig),1,1))
    local[:,:,:3,:3]=np.stack((x,y,z),axis=-2)
    local[:,:,:3,3]=bear.rest
    return local


def rot(v):
    return Rotation.from_rotvec(np.radians(v)).as_matrix()


def angles(m):
    return Rotation.from_matrix(m.reshape(-1,3,3)).as_rotvec(degrees=True).reshape(m.shape[:-2]+(3,))


def axis_rot(axis,deg):
    values=np.array(deg)
    v=np.zeros(values.shape+(3,))
    v[...,axis]=values
    return rot(v)


def correct_heading(bear,motion):
    pose=bear.global_pose(motion)
    f=np.median(pose[:18,30,:3,3]-pose[:18,39,:3,3],axis=0)
    yaw=np.arctan2(f[0],f[2])
    result=motion.copy()
    result[:,ROOT,:3,:3]=Rotation.from_euler('y',-yaw).as_matrix()@motion[:,ROOT,:3,:3]
    return result,float(np.degrees(yaw))


def resample(seq,src,targets):
    targets=np.clip(targets,src[0],src[-1])
    out=np.tile(np.eye(4),(len(targets),seq.shape[1],1,1))
    for k in range(seq.shape[1]):
        out[:,k,:3,:3]=Slerp(src,Rotation.from_matrix(seq[:,k,:3,:3]))(targets).as_matrix()
        for j in range(3):
            out[:,k,j,3]=np.interp(targets,src,seq[:,k,j,3])
    return out


def load_bear(source):
    return Bear(source/'Original/grizzly-bear-rigged/grizzly-bear-rigged.glb')
