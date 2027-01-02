"""Re-export from the retained Blend, in a new offline workspace only."""
from pathlib import Path
import bpy,sys,json,hashlib
recipe,out=map(lambda s:Path(s).absolute(),sys.argv[sys.argv.index('--')+1:])
cfg=json.loads(recipe.read_bytes())
if out.resolve()!=out or out.exists():raise ValueError('Specify a new physical output directory')
source=Path(cfg['blend'])
if source.resolve()!=source or hashlib.sha256(source.read_bytes()).hexdigest()!=cfg['sha256']:raise ValueError(source)
out.mkdir(parents=True)
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
proof={}
for row in cfg['meshes']:
    key=row['name']
    if Path(key).name!=key:raise ValueError(key)
    obj=bpy.data.objects.get(key)
    if not obj:raise ValueError((key,[v.name for v in bpy.data.objects if v.type=='MESH'][:4]))
    group=[v for v in bpy.data.objects if v.name.startswith('UCX_'+key+'_')]
    if 'collision_boxes'in row and len(group)!=row['collision_boxes']:raise ValueError((key,len(group),row['collision_boxes']))
    bpy.ops.object.select_all(action='DESELECT')
    for v in [obj,*group]:
        v.hide_viewport=False;v.hide_set(False);v.hide_render=False;v.select_set(True)
    bpy.context.view_layer.objects.active=obj
    if len(bpy.context.selected_objects)!=1+len(group):raise ValueError(key)
    world=obj.matrix_world.copy()
    if cfg['kind']=='ARENA':obj.location=(0,0,0)
    bpy.context.view_layer.update()
    options=dict(path_mode='STRIP') if cfg['kind']=='OFFICE' else {}
    if 'FINISHED' not in bpy.ops.export_scene.fbx(filepath=str(out/(key+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,add_leaf_bones=False,**options):raise ValueError(key)
    obj.matrix_world=world
    proof[key]=dict(triangles=len(obj.data.loop_triangles),vertices=len(obj.data.vertices),slots=[s.name for s in obj.material_slots],collision=len(group))
(out/'geometry.json').write_text(json.dumps(dict(blender=bpy.app.version_string,meshes=proof),indent=2),'utf-8')
