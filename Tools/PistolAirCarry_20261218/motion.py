"""Extract G18 R2 gun travel as one camera-space rigid transform. Never import airborne finger tracks."""
from pathlib import Path
import os,sys,json,hashlib
import numpy as np
from scipy.spatial.transform import Rotation
here=Path(__file__).resolve().parent;project=here.parents[1]
art=Path(os.environ.get('FPS_WEAPON_ART','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
work=project/'Work'/here.name
work.mkdir(exist_ok=True,parents=True)
def resolve(folder,rel):
    source=art/folder/rel
    return source if source.is_file() else project/'Work'/folder/rel
rig=resolve('G18X13_20261218','rig.npz')
skeleton=np.load(rig)
names=skeleton['names'].tolist();parents=skeleton['parents'].tolist()
rest=skeleton['rest'].astype(float)
gun=names.index('WPN_root')
# Blender forward -Y, UE imported +Y. The pistol camera basis has -90 degrees yaw.
camera=np.array([[0.,-1.,0.],[-1.,0.,0.],[0.,0.,1.]])
def world(file):
    data=np.load(file)
    c=data['channels'].astype(float);hz=int(data['fps'])
    p=np.broadcast_to(np.eye(4),c.shape[:2]+(4,4)).copy()
    p[:,:,:3,3]=c[:,:,:3]*100.
    p[:,:,:3,:3]=Rotation.from_quat(c[:,:,[4,5,6,3]].reshape(-1,4)).as_matrix().reshape(*c.shape[:2],3,3)
    for i,parent in enumerate(parents):
        if parent:
            j=names.index(parent);p[:,i]=p[:,j]@np.linalg.inv(rest[j])@rest[i]@p[:,i]
        else:p[:,i]=rest[i]@p[:,i]
    return p,hz
def src(key):return resolve('G18X13_Hands_R2_20261218','Single/'+key+'.npz')
idle=world(src('idle'))[0][0]
header=['// Generated from approved G18 V9 R2 by Tools/'+here.name+'/motion.py.',
        '// Camera-space displacement (cm) and rotation vector (radians), relative to the seated weapon.']
def line(a):return '{'+','.join(f'{x:.8f}f' for x in a)+'}'
header.append('static const FVector Pivot'+line(camera@idle[gun,:3,3])+';')
manifest={}
for key,name in [('jump','Takeoff'),('freefall_loop','Fall'),('jump_land','Touchdown')]:
    file=src(key);poses,hz=world(file);g=poses[:,gun]
    rel=camera@(g[:,:3,:3]@idle[gun,:3,:3].T)@camera.T
    d=(g[:,:3,3]-idle[gun,:3,3])@camera.T
    rows=np.column_stack((d,Rotation.from_matrix(rel).as_rotvec()))
    # Fade the few residual tenths of a cm out at the end of each finite phrase.
    if name=='Fall':
        rows-=rows[0]+np.linspace(0,1,len(g))[:,None]*(rows[-1]-rows[0])
    else:
        u=np.clip((np.arange(len(g))-(len(g)-1-.12*hz))/(.12*hz),0,1)
        rows-=u[:,None]**2*(3.-2.*u[:,None])*rows[-1]
        rows[0]=0.
    header+=['static constexpr float '+name+'Hz='+str(hz)+'.f;','static constexpr FKey '+name+'[]={']
    header.extend('    '+line(row)+',' for row in rows);header.append('};')
    record=dict(source=str(file),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),frames=len(g),hz=hz)
    for side in ('l','r'):
        i=names.index('hand_'+side)
        diff=(np.linalg.inv(g)@poses[:,i])[:,:3,3]-(np.linalg.inv(idle[gun])@idle[i])[:3,3]
        record['input_wrist_'+side+'_travel_cm']=round(float(np.linalg.norm(diff,axis=1).max()),4)
    manifest[key]=record
out=project/'Source/FPSGAME/Weapons/G18AirMotion.inl'
out.write_text('\n'.join(header)+'\n',encoding='utf8')
(work/'source.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print('G18 R2 rigid motion',out)
