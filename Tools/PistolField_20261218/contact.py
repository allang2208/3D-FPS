"""Broad pad contact adjustments in mm. Reproject into the V9 bind using the actual single-arm weights."""
import sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'SinglePistolFit_20261218'))
from compare import *
result=here.parents[1]/'Work'/here.name
d=Model('V','Revised');d.parents=json.load(open(job/'Revised/V.json'))['parents']
adj=correction(d)
gun=d.f[d.ids>=3].astype('i')
arm=d.arm
def posed(y):
    b=matrix(y['b']);w=np.array(y['c'])
    offsets=np.zeros_like(d.v)
    offsets[arm]=(w@adj.reshape(len(w),-1)).reshape(-1,3)
    m=trans(np.linalg.inv(b[d.id('WPN_root')]),skin(d,b,offsets))*1000.
    to_local=(np.linalg.inv(b[d.id('WPN_root')])@b@d.ri)[:,:3,:3]
    J=(d.w[arm]@to_local.reshape(-1,9)).reshape(-1,3,3)*100
    return m,J
def inside(m):
    w=igl.fast_winding_number(m,gun,m[arm])
    idx=arm[w<-.66]
    dst,tid,pts=igl.point_mesh_squared_distance(m[idx],m,gun)
    r=np.sqrt(dst)
    return {str(k):round(float(r[d.tags[idx]==k].max()),2) for k in np.unique(d.tags[idx]) if np.any(r[d.tags[idx]==k]>0.7)}
b=np.zeros_like(d.v[arm])
m,J=posed(d.clips['sprint'][2])
def push(loc,rad,delta,region):
    field=np.exp(-.5*np.sum(((m[arm]-loc)/rad)**2,axis=1))
    wanted=np.logical_or.reduce([np.char.startswith(d.tags[arm],k) for k in region])
    # Smooth the anatomical mask across the joint, avoiding a hard bend.
    w=field*wanted
    b[:]+=np.linalg.pinv(J,rcond=.15)@np.array(delta)*w[:,None]
palm=['hand','index_metacarpal','middle_metacarpal','ring_metacarpal','pinky_metacarpal','thumb_01']
push([-3,-79,-84],[12,10,14],[-.34,-3.65,1.06],palm)
push([-16,-29,-19],[9,16,13],[-1.3,0,0],['index_01','index_metacarpal'])
push([-5,-81,-94],[8,8,7],[-.44,-2.,-1.3],['hand_r'])
push([12,-30,-9],[6,14,10],[.66,0,0],['thumb'])
seat=b.copy()
push([-9,45,0],[8,14,12],[-4.75,0,.25],['index'])
if __name__=='__main__':
    for role in ['idle','sprint','aim','fire','reload']:
        m,J=posed(d.clips[role][1])
        print(role,inside(m))
        m[arm]+=(J@(b if role=='sprint' else seat)[:,:,None])[:,:,0]
        print('new',inside(m))
    remap=cKDTree(d.v[arm]).query(co*[1,-1,1])[1]
    np.save(result/'pad.npy',(b-seat)[remap]*[1,-1,1]*.1)
    np.save(result/'seat.npy',seat[remap]*[1,-1,1]*.1)
