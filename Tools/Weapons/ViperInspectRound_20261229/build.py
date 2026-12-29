"""Blender 5.1. Append the factory display cartridge to the two final single-pistol carriers."""
from pathlib import Path
import bpy, sys, json, hashlib
from mathutils import Vector
import numpy as np
from io_scene_fbx import export_fbx_bin as fbx

BONE='N9_DisplayRound'
SLOT='M_PitViper2011_DisplayRound'
out=Path(sys.argv[sys.argv.index('--')+1])
library=out.parent
vb=library/'PitViperVenomBite_20261228/Game_R5'
vc=library/'PitViperPenumbra_20261229/Model_R4'
out.mkdir(parents=True,exist_ok=True)
base=vb/'Hosts/single.fbx'
factory=json.loads((vb/'Hosts/rigs.json').read_text(encoding='utf-8-sig'))['single']
project=Path(__file__).resolve().parents[3]
stems={
    'SK_VB05_single':(vb/'SlideRepair_R2/Rigs/VB05_Repaired_Single.blend','VenomBite_R5'),
    'SK_DEB01_single':(vc/'Rigs/DEB01_Single.blend','VectorCalibration_R4'),
}
def digest(file):
    with file.open('rb') as h:return hashlib.sha256(h.read()).hexdigest()

def carrier():
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE' and BONE in o.data.bones)
    ref=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    # Transfer in the actual reference bone's space, independent of each FBX's scene scale.
    bind=ref.matrix_world.inverted() @ arm.matrix_world @ arm.data.bones[BONE].matrix_local
    return arm,ref,bind

def extract():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(base),use_anim=False)
    arm,ref,bind=carrier()
    me=ref.data
    index=ref.vertex_groups[BONE].index
    selected={p.index for p in me.vertices if any(g.group==index and g.weight>.999 for g in p.groups)}
    if not selected:raise RuntimeError('The source does not contain a weighted display cartridge')
    triangles=[t for t in me.loop_triangles if all(v in selected for v in t.vertices)]
    slots={t.material_index for t in triangles}
    interfaces={factory['materials'][m]['mat'] for m in slots}
    if not triangles or len(interfaces)!=1:raise RuntimeError(('Source material binding',slots,interfaces))
    active=sorted({i for t in triangles for i in t.vertices})
    remap={i:j for j,i in enumerate(active)}
    vertex=[tuple(bind.inverted()@me.vertices[i].co) for i in active]
    faces=[tuple(remap[v] for v in t.vertices) for t in triangles]
    loop=[li for t in triangles for li in t.loops]
    uv=[[tuple(layer.data[li].uv) for li in loop] for layer in me.uv_layers]
    normal=[tuple((bind.to_3x3().transposed()@me.corner_normals[i].vector).normalized()) for i in loop]
    return vertex,faces,uv,normal,interfaces.pop()

# Same single-cluster-frame export as both approved carriers. Keep morphs on
# the current base mesh; do not emit a second bind pose from a shape key.
base_pose=fbx.fbx_data_bindpose_element
base_array=fbx.elem_data_single_float64_array
bind_cache={}
def cluster_pose(*args,**kwargs):
    if len(args)==4:return
    matrices=base_pose(*args,**kwargs)
    elements=args[0].elems
    if elements[-1].id!=b'Pose':raise RuntimeError('Unexpected FBX bind layout')
    elements.pop()
    bind_cache['object']=np.array(matrices[0],dtype=np.float64)
    return matrices
def cluster_array(owner,key,data,*args,**kwargs):
    if key==b'Transform' and 'object' in bind_cache:
        bind_cache['cluster']=owner
        return
    if key==b'TransformLink' and bind_cache.get('cluster') is owner:
        link=np.asarray(data,dtype=np.float64).reshape(4,4).T
        relative=np.linalg.solve(link,bind_cache['object'])
        base_array(owner,b'Transform',relative.T.flatten().tolist())
        del bind_cache['cluster']
    return base_array(owner,key,data,*args,**kwargs)
fbx.fbx_data_bindpose_element=cluster_pose
fbx.elem_data_single_float64_array=cluster_array

def build(stem,scene,sub,cartridge):
    vertex,faces,uv,normal,material=cartridge
    bpy.ops.wm.open_mainfile(filepath=str(scene),load_ui=False)
    arm,ref,bind=carrier()
    if SLOT in ref.data.materials:raise RuntimeError('Display round already on this carrier')
    me=bpy.data.meshes.new('FactoryInspectCartridge')
    me.from_pydata([tuple(bind@Vector(p)) for p in vertex],[],faces,shade_flat=False)
    me.update()
    me.materials.append(bpy.data.materials.new(SLOT))
    for i,layer in enumerate(ref.data.uv_layers):
        tex=me.uv_layers.new(name=layer.name)
        tex.data.foreach_set('uv',np.asarray(uv[min(i,len(uv)-1)],dtype=np.float32).ravel())
    for layer in ref.data.color_attributes:
        data=me.color_attributes.new(name=layer.name,type=layer.data_type,domain=layer.domain)
        data.data.foreach_set('color',np.ones(len(data.data)*4,dtype=np.float32))
    nmat=bind.to_3x3().inverted().transposed()
    me.normals_split_custom_set([(nmat@Vector(v)).normalized() for v in normal])
    obj=bpy.data.objects.new('FactoryInspectCartridge',me)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world=ref.matrix_world.copy()
    obj.vertex_groups.new(name=BONE).add(list(range(len(vertex))),1.0,'REPLACE')
    bpy.ops.object.select_all(action='DESELECT')
    ref.select_set(True);obj.select_set(True)
    bpy.context.view_layer.objects.active=ref
    bpy.ops.object.join()
    bpy.ops.object.select_all(action='DESELECT')
    ref.select_set(True);arm.select_set(True);bpy.context.view_layer.objects.active=arm
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(stem+'.blend')),compress=True,relative_remap=False)
    bind_cache.clear()
    dst=out/(stem+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(dst),use_selection=True,object_types={'ARMATURE','MESH'},
        use_mesh_modifiers=False,mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,
        use_tspace=True,axis_forward='-Y',axis_up='Z',path_mode='STRIP')
    pkg='/Game/Weapons/PitViper2011/'+sub+'/'+stem
    return dict(source=scene.relative_to(library).as_posix(),source_sha256=digest(scene),file=dst.name,
        sha256=digest(dst),target=pkg,prior=digest(project/'Content'/(pkg[6:]+'.uasset')),
        morphs=len(ref.data.shape_keys.key_blocks)-1,display_faces=len(faces),material=material)

round_mesh=extract()
report=dict(source=base.relative_to(library).as_posix(),bone=BONE,slot=SLOT,factory=factory['ue_path'],
            variants=[build(s,f,d,round_mesh) for s,(f,d) in stems.items()])
(out/'inputs.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
print('INSPECT_CARRIERS_READY',[(x['file'],x['display_faces'],x['morphs']) for x in report['variants']],flush=True)
