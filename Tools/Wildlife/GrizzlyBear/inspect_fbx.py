"""Read-only Blender FBX round trip for an explicit rig diagnosis."""
from pathlib import Path
import sys, json
import bpy
import numpy as np
from io_scene_fbx.parse_fbx import parse

dest=Path(sys.argv[sys.argv.index('--')+1])
original=Path(bpy.data.filepath).parent.parent
scene=bpy.context.scene
rig=bpy.data.objects['Armature']
report={}
def find(e,tag):
    return next(n for n in e.elems if n.id==tag)

def matrix(e,k):
    return np.reshape(find(e,k).props[0],(4,4)).T

def residual(path):
    data,_=parse(str(path))
    obj=find(data,b'Objects')
    pose=find(obj,b'Pose')
    links={e.props[1]:e.props[2] for e in find(data,b'Connections').elems if e.props[0]==b'OO'}
    poses={find(e,b'Node').props[0]:matrix(e,b'Matrix') for e in pose.elems if e.id==b'PoseNode'}
    mesh=next(e.props[0] for e in obj.elems if e.id==b'Model' and e.props[-1]==b'Mesh')
    clusters={e.props[0]:e for e in obj.elems if e.id==b'Deformer' and e.props[-1]==b'Cluster'}
    # Transform is mesh-to-bone, TransformLink is bone-to-world in the binary stream.
    pairs=[(matrix(c,b'TransformLink'),matrix(c,b'Transform')) for c in clusters.values()]
    err=np.stack([a@b-poses[mesh] for a,b in pairs])
    return {'clusters':len(pairs),'translation_residual_cm':float(np.max(np.abs(err[:,:3,3]))),
            'basis_residual':float(np.max(np.abs(err[:,:3,:3])))}

def load(file,animate):
    before=set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(original/'Exports'/file),use_anim=animate,anim_offset=0.,
                             ignore_leaf_bones=False,automatic_bone_orientation=False)
    imported=set(scene.objects)-before
    return next(obj for obj in imported if obj.type=='ARMATURE'),next((ob for ob in imported if ob.type=='MESH'),None)

def pose(a,act):
    a.animation_data_create()
    a.animation_data.action=act
    a.animation_data.action_slot=act.slots[0]


def evaluated(obj):
    mesh=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    xyz=np.empty((len(mesh.data.vertices),3),'f')
    mesh.data.vertices.foreach_get('co',xyz.ravel())
    m=np.asarray(mesh.matrix_world)
    return xyz@m[:3,:3].T+m[:3,3]


lods=[]
for i in range(3):
    key=f'SK_GrizzlyBear_LOD{i}'
    src=bpy.data.objects[key]
    src.hide_set(False)
    rec=report[key]=residual(original/'Exports'/(key+'.fbx'))
    sk,mesh=load(key+'.fbx',False)
    sk.data.pose_position='REST'
    rig.data.pose_position='REST'
    bpy.context.view_layer.update()
    p,q=evaluated(src),evaluated(mesh)
    rec['vertices']=[len(p),len(q)]
    rec['bind_max_vertex_cm']=float(np.linalg.norm(p-q,axis=1).max()) if len(p)==len(q) else None
    print(key,rec,flush=True)
    lods.append((src,sk,mesh,rec))
rig.data.pose_position='POSE'
for role,frames in [('Idle',[0,34,72]),('Walk',[0,18,19,24,49]),('Run',[1,4,16,26])]:
    label='A_WL_GrizzlyBear_'+role
    pose(rig,bpy.data.actions[label])
    anim,_=load(label+'.fbx',True)
    act=anim.animation_data.action
    print(role,act.name,act.frame_range[:],scene.render.fps,flush=True)
    for src,sk,mesh,rec in lods:
        sk.data.pose_position='POSE'
        rec[role]={}
    for frame in frames:
        scene.frame_set(frame)
        # An animation-only FBX has no skin clusters. Blender takes its first
        # pose as "rest". Transfer its actual posed matrices, not local deltas
        # relative to that inferred rest pose, onto the mesh FBX reference.
        pose_matrices={p.name:anim.matrix_world @ p.matrix for p in anim.pose.bones}
        for src,sk,mesh,rec in lods:
            inv=sk.matrix_world.inverted()
            for p in sk.pose.bones:
                local=inv @ pose_matrices[p.name]
                if p.parent:
                    relative=p.parent.bone.matrix_local.inverted() @ p.bone.matrix_local
                    local=(inv @ pose_matrices[p.parent.name] @ relative).inverted() @ local
                else:
                    local=p.bone.matrix_local.inverted() @ local
                p.matrix_basis=local
        bpy.context.view_layer.update()
        for src,sk,mesh,rec in lods:
            v1,v2=evaluated(src),evaluated(mesh)
            if len(v1)==len(v2):
                dif=np.linalg.norm(v1-v2,axis=1)
                rec[role][frame]=[float(dif.max()),float(dif.mean())]
    print(role,lods[0][3][role],flush=True)
dest.write_text(json.dumps(report,indent=2),encoding='utf-8')
