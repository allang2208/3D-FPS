"""Export rest topology and the two editable pose sources for same-camera measurement."""
import os,json,sys
from pathlib import Path
import bpy
import numpy as np
work=Path(os.environ['MOTH_REVIEW_WORK'])
src=Path(os.getenv('FPSGAME_MOTH_SRC','F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth'))
batch=Path(os.getenv('FPSGAME_MOTH_FLIGHT_BATCH','F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227'))
raw=json.loads((work/'ue.json').read_bytes())
bones=raw['bones']
def read_mesh(mesh):
    mesh.calc_loop_triangles()
    mesh.calc_tangents()
    def pull(seq,prop,n,dtype='f4'):
        result=np.empty((len(seq),n),dtype)
        seq.foreach_get(prop,result.ravel())
        return result
    xyz=pull(mesh.vertices,'co',3)*100.
    inds=pull(mesh.loops,'vertex_index',1,'i4').ravel()
    uv=pull(mesh.uv_layers.active.data,'uv',2)
    norm=pull(mesh.loops,'normal',3)
    tangent=pull(mesh.loops,'tangent',3)
    tangent=np.column_stack((tangent,pull(mesh.loops,'bitangent_sign',1)))
    faces=pull(mesh.loop_triangles,'loops',3,'i4')
    return xyz,inds,uv,norm,tangent,faces
versions=[('v5',src)] if (batch/'Before/ue-r4.json').exists() else [('v3',batch/'Before'),('r4',src)]
for version,folder in versions:
    bpy.ops.wm.open_mainfile(filepath=str(folder/'Master/Moth_RiggedAnim.blend'))
    sc=bpy.data.scenes['Scene']
    bpy.context.window.scene=sc
    arm=bpy.data.objects['Armature']
    mesh=bpy.data.objects['SK_CrimsonAntlerMoth']
    if folder==src:
        xyz,inds,uv,norm,tangent,faces=read_mesh(mesh.data)
        weights=np.zeros((len(xyz),len(bones)),dtype='f4')
        for v in mesh.data.vertices:
            for g in v.groups:weights[v.index,bones.index(mesh.vertex_groups[g.group].name)]=g.weight
        groups=weights.argmax(1)
        j=np.argsort(-weights,axis=1)[:,:8]
        w=np.take_along_axis(weights,j,axis=1)
        print('DATA',len(xyz),len(inds),len(faces),'max influence',np.max(np.sum(weights>0,axis=1)),'min',w.sum(1).min(),'uv',uv.min(0),uv.max(0))
        w/=w.sum(1,keepdims=True)
        np.savez(work/'mesh.npz',xyz=xyz,inds=inds,uv=uv,norm=norm,tangent=tangent,faces=faces,j=j.astype('i4'),w=w,groups=groups)
    mats={}
    for key,data in raw['clips'].items():
        action=bpy.data.actions['AS_CrimsonAntlerMoth_'+key]
        arm.animation_data.action=action
        arm.animation_data.action_slot=action.slots[0]
        poses=[]
        for frame in range(len(data)):
            sc.frame_set(frame)
            poses.append([list(map(list,arm.pose.bones[n].matrix@arm.data.bones[n].matrix_local.inverted())) for n in bones])
        a=np.array(poses,dtype='f4')
        a[:,:,:3,3]*=100
        mats[key]=a
    np.savez(work/(version+'.npz'),**mats)
