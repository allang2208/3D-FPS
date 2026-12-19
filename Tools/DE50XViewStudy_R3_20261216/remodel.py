"""V2.2. Local cosmetic waist only. Preserve the V2.1 heel, all original UV loops and the upper silhouette."""
import bpy,sys,os
import numpy as np
from pathlib import Path
from mathutils import Matrix
root=Path(__file__).resolve().parents[2]
out=root/'Work'/Path(__file__).resolve().parent.name
src=Path(os.getenv('ART_MASTER','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2_1/DE50X_V2_1.blend'))
bpy.ops.wm.open_mainfile(filepath=str(src))
sc=bpy.context.scene
def ramp(a,b,x):
    u=np.clip((x-a)/(b-a),0,1)
    return u*u*(3-2*u)
def sculpt(p):
    # Pull the flanks in only along the illustrated hand contact area.
    q=p.copy();x,y,z=p.T
    # Keep each long, flat insert coplanar. Transition only outside the decorative panels.
    g=ramp(.34,.47,x)*ramp(.44,.285,z)
    waist=ramp(.38,.05,z)*ramp(-.91,-.69,z)
    center=.761-.244*z
    q[:,0]-=.100*g*(x-center)
    q[:,1]*=1-.085*g
    return q
def inpose(v):
    return v[:,[1,0,2]]*[10.1,-10.1,10.1]+[-.11,42.7,-11.68]
points=[];old=[];tri=[];length=0
for ob in sc.objects:
    if ob.type!='MESH':continue
    me=ob.data
    # original mesh in the same render space used by R2
    v=np.array([p.co[:] for p in me.vertices])
    world=np.array(ob.matrix_world)
    r=world[:3,:3];t=world[:3,3]
    p=v@r.T+t
    q=sculpt(p)
    if np.max(abs(p-q))>.000001:
        # Existing artist normals follow the same smooth deformation as the vertices.
        J=np.stack([(sculpt(p+vec)-sculpt(p-vec))/.0002 for vec in .0001*np.eye(3)],axis=2)
        ns=np.array([l.vector[:] for l in me.corner_normals])
        vi=[l.vertex_index for l in me.loops]
        trans=np.linalg.inv(r)[None]@J@r[None]
        changed=np.einsum('ijk,ik->ij',np.linalg.inv(trans).transpose(0,2,1)[vi],ns)
        changed/=np.maximum(1.e-9,np.linalg.norm(changed,axis=1)[:,None])
        me.vertices.foreach_set('co',np.ascontiguousarray((q-t)@np.linalg.inv(r).T,dtype='f').ravel())
        me.update()
        me.normals_split_custom_set(changed.tolist())
    me.calc_loop_triangles()
    tri.extend([[i+length for i in f.vertices] for f in me.loop_triangles])
    old.append(inpose(p));points.append(inpose(q))
    length+=len(v)
np.savez(out/'props.npz',R2=np.vstack(old),R3=np.vstack(points),tri=np.array(tri))
sc['Version']='V2.2 / local grip silhouette / R3'
sc['Reference']='DE50X R2 redline and V2.1 art master'
sc['UV Note']='Retains V2.1 material islands and texture pack'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Art/DE50X_V2_2.blend'),relative_remap=False)
