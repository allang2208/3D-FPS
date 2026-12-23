"""The whole collar is one load. Only the tapered rock supplies collision."""
import bpy,numpy as np,sys
from pathlib import Path
root=Path(sys.argv[-1]);base=root/'Master'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=.01
mat=bpy.data.materials.new("M_Loadbearer")
def geo(label,source):
    data=bpy.data.meshes.new(label)
    data.from_pydata(source['V'].tolist(),[],source['T'].tolist());data.update()
    data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
    data.uv_layers.new(name='UVMap').data.foreach_set('uv',source['uv'].astype('f').ravel())
    data.normals_split_custom_set(source['norm'].reshape(-1,3).tolist())
    data.materials.append(mat)
    return data
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:ob.hide_set(False);ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
def export(name,obs,skeletal=False):
    select(obs)
    bpy.ops.export_scene.fbx(filepath=str(root/'Export'/(name+'.fbx')),use_selection=True,
        object_types={'ARMATURE','MESH'} if skeletal else {'MESH'},add_leaf_bones=False,
        use_mesh_modifiers=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        primary_bone_axis='Y',secondary_bone_axis='X',armature_nodetype='NULL',bake_anim=False,
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',path_mode='STRIP')
def hull(name,i,pairs):
    mesh=bpy.data.meshes.new('SimpleHull')
    pts=[]
    for x,y,z,w,d in pairs:
        pts.extend([(x+a*w,y+b*d,z) for a,b in [(-1,-.7),(-.78,-1),(.78,-1),(1,-.7),(1,.7),(.78,1),(-.78,1),(-1,.7)]])
    faces=[list(reversed(range(8))),list(range(8,16))]+[[k,(k+1)%8,8+(k+1)%8,8+k] for k in range(8)]
    mesh.from_pydata(pts,[],faces);mesh.update()
    ob=bpy.data.objects.new('UCX_'+name+'_%02d'%i,mesh);scene.collection.objects.link(ob)
    return ob
name='SM_LB_BridledStone'
obj=bpy.data.objects.new(name,geo(name,np.load(base/(name+'.npz'))))
scene.collection.objects.link(obj)
levels=[(0,0,-1,54,40),(-3,0,38,43,30),(-5,1,90,34,24),(-10,5,151,23,17),(-15,10,204,6,5)]
shells=[hull(name,i,levels[i:i+2]) for i in range(len(levels)-1)]
export(name,[obj,*shells])
for ob in shells:ob.hide_set(True);ob.hide_render=True
for tag,side in [('LB_EyeA',-69.),('LB_EyeB',69.)]:
    pin=bpy.data.objects.new(tag,None);scene.collection.objects.link(pin)
    pin.parent=obj;pin.location=(side,0,14);pin.empty_display_size=6
bpy.ops.wm.save_as_mainfile(filepath=str(base/(name+'.blend')),compress=True)
