from pathlib import Path
import json,re,numpy as np
from scipy.spatial.transform import Rotation as R
base=Path.cwd()
r8=(base/'Content').resolve().parent/'ArtProduction/SourceAssets/Weapons/M4A1_MW19_20261217/R8'
src=json.loads((r8/'Source/source.json').read_text())
def path(k):
    r=src['sequences'][k]['records'][0]
    x=np.load(r8/f"Source/Records/{r['record']}.npz");n=len(x['p'])
    data=np.tile(np.eye(4),(n,len(src['names']),1,1))
    data[:,:,:3,3]=x['p']*2.54
    data[:,:,:3,:3]=R.from_quat(x['q'].reshape(-1,4)).as_matrix().reshape(n,-1,3,3)
    for j,p in enumerate(src['parents']):
        if p>=0:data[:,j]=data[:,p]@data[:,j]
    return {name:data[:,idx] for idx,name in enumerate(src['names'])}
def angles(A,B):
    return np.rad2deg(R.from_matrix(A[...,:3,:3].swapaxes(-1,-2)@B[...,:3,:3]).magnitude())
def features(w,h,steps):
    p=(np.linalg.inv(w)@h)[:,:3,3]
    return np.linalg.norm(np.diff(p,axis=0),axis=1)/steps,angles(w[:-1],w[1:])/steps,np.linalg.norm(np.diff(w[:,:3,3],axis=0),axis=1)/steps

x=path('reload_empty')
w=x['tag_sling']
h=x['j_mid_le_1']
c=x['tag_camera']
hand,body,_=features(w,h,1/30)
eye=angles(c[:-1],c[1:])
# Same axis convention as camframe() and basis() in motion.py. Static
# offsets and camera basis cancel in frame-to-frame rotation magnitudes.
axes=np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
gun=R.from_matrix(axes@w[:,:3,:3]@axes.T)
e=R.from_matrix(np.linalg.inv(c)[:,:3,:3]).as_euler('xyz')
camera=R.from_matrix(axes@R.from_euler('XZY',e[:,[0,2,1]]*[1,-1,-1]).as_matrix()@axes.T)
rel=camera.inv()*gun
screen=np.degrees((rel[:-1].inv()*rel[1:]).magnitude())
records={'sequence':'reload_empty','record':src['sequences']['reload_empty']['records'][0]['record'],
         'fps':30,'source_frames':len(w),'units':['source_frame','palm_cm_s','body_deg_per_frame','eye_deg_per_frame','gun_in_eye_deg_per_frame'],
         'motion':[[k,round(float(hand[k]),3),round(float(body[k]/30),3),round(float(eye[k]),3), round(float(screen[k]),3)] for k in range(50,61)]}
print(records)
if __name__=='__main__':
    import sys
    if len(sys.argv)>1:(Path(sys.argv[1])/'donor.json').write_text(json.dumps(records,indent=2),'utf8')
