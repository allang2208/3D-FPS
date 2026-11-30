"""Fit a changed/new shirt to the accepted gravity sling with snug back-corridor hulls."""
import copy
import numpy as np
from scipy.spatial.transform import Rotation

def update_hanging(recipe,translation,deform_native,surface,bones,native,tilt_rot=None):
    result=copy.deepcopy(recipe)
    old_center=np.asarray(result['center'])
    tilt=tilt_rot if tilt_rot is not None else np.eye(3)
    new_center=old_center+translation
    result['center']=new_center.tolist()
    probes=np.asarray(result['probes'])
    result['probes']=((probes-old_center)@tilt.T+new_center).tolist()
    by_name={b['name']:b for b in bones}
    for tether in result['tethers']:
        point=np.asarray(tether['point']);before=np.zeros(3);after=np.zeros(3)
        for support in tether['support']:
            bone=by_name[support['bone']];matrix=Rotation.from_quat(bone['rotation']).as_matrix();position=np.asarray(bone['position'])
            p=np.asarray(support['local'])@matrix.T+position;moved=p+deform_native(p[None,:])[0]
            support['local']=((moved-position)@matrix).tolist();before+=p*support['weight'];after+=moved*support['weight']
        point_moved=(point-old_center)@tilt.T+new_center
        tether['point']=point_moved.tolist()
        # Near-taut 1.2 mm rest slack so tether & back-corridor hull jointly support the settled pouch
        tether['length']=float(np.linalg.norm(point_moved-after)+.12)
    z=surface['polar_z'];angles=surface['angles'];r=surface['radius'];c=surface['centers']
    cloud_norm=np.stack([c[:,0,None]+r*np.cos(angles),c[:,1,None]+r*np.sin(angles),np.broadcast_to(z[:,None],r.shape)],axis=-1).reshape(-1,3)
    valid=np.all(np.isfinite(cloud_norm),axis=1)
    # Restrict hull construction to the actual sling back-and-rib corridor so outer deltoids,
    # buttocks or flared robe sides never create an invisible flat wall 5-9 cm behind the spine!
    corridor=(cloud_norm[:,0]>=-12.5)&(cloud_norm[:,0]<=15.5)
    cloud=native(cloud_norm[valid&corridor])
    edges=np.linspace(by_name['pelvis']['position'][2],by_name['neck_01']['position'][2]+2,7)
    hull_angles=np.arange(12)*np.pi/6;normals=np.c_[np.cos(hull_angles),np.sin(hull_angles),np.zeros(12)];hulls=[]
    for a,b in zip(edges[:-1],edges[1:]):
        a-=.5;b+=.5;s=cloud[(cloud[:,2]>=a)&(cloud[:,2]<=b)]
        if len(s)<4:raise RuntimeError('Incomplete native sling torso band')
        # 94th percentile offset lets minor garment creases graze instead of shoving the bag into mid-air
        proj=np.quantile(s@normals.T,.94,axis=0)
        planes=np.vstack([np.c_[normals,-proj-.04],[0,0,-1,a],[0,0,1,-b]])
        name=min(('pelvis','spine_01','spine_02','spine_03','spine_04','spine_05'),key=lambda n:abs(by_name[n]['position'][2]-(a+b)*.5))
        bone=by_name[name];matrix=Rotation.from_quat(bone['rotation']).as_matrix();ns=planes[:,:3]@matrix;ds=planes[:,3]+planes[:,:3]@bone['position']
        hulls.append({'bone':name,'side_planes':12,'planes':(np.c_[ns,ds]/np.linalg.norm(ns,axis=1)[:,None]).tolist()})
    result['hulls']=hulls;return result
