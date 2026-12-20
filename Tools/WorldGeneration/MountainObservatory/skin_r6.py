"""R6 skin redistribution and isolated mesh exports. No reference-pose changes."""
from pathlib import Path
import sys,bpy,numpy as np
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inspect_fit_r6 import targets,M
OUT=M/'R6'
def apply(mesh,role):
    data=np.load(OUT/(role+'_weights.npz'))
    names=list(data["names"]);original=data["original"]
    assert len(mesh.data.vertices)==len(data["original"])
    groups=[mesh.vertex_groups[n] for n in names]
    for i,row in zip(data['indices'],data['w']):
        i=int(i)
        assert np.linalg.norm(np.asarray(mesh.data.vertices[i].co)-original[i])<.001
        for k in [g.group for g in mesh.data.vertices[i].groups]:mesh.vertex_groups[k].remove([i])
        for j in np.flatnonzero(row):groups[j].add([i],float(row[j]),"REPLACE")
    mesh.data.update()
    if role in ("Female","Male"):
        from collar_r6 import fit
        fit(mesh,role)
def export(role,rig,mesh):
    doc=role=="Doctor"
    rig.animation_data_clear()
    for pb in rig.pose.bones:pb.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True);rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    base="SK_Obs_Scientist_R6" if doc else f"SK_Obs_Assistant{role}_Body_R6"
    bpy.ops.export_scene.fbx(filepath=str(OUT/(base+".fbx")),use_selection=True,object_types={"ARMATURE","MESH"},axis_forward="Y" if doc else "-Y",axis_up="Z",apply_unit_scale=True,apply_scale_options="FBX_SCALE_UNITS" if doc else "FBX_SCALE_NONE",add_leaf_bones=False,bake_anim=False,mesh_smooth_type="FACE",use_mesh_modifiers=doc,path_mode="STRIP",use_tspace=doc)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(role+".blend")),copy=True,relative_remap=True)
if __name__=='__main__':
    for role,n in [('Doctor','Rise'),('Female','Female_Idle'),('Male','Male_Idle')]:
        bpy.ops.wm.open_mainfile(filepath=str(targets[n]))
        rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
        mesh=next(o for o in bpy.context.scene.objects if o.type=='MESH' and o.name.startswith('SK_'))
        apply(mesh,role)
        export(role,rig,mesh)
