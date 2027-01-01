"""Publish only the released game props. Requires an FPSGAME UE Python queue ticket."""
from pathlib import Path
import sys,json,unreal as ue
here=Path(__file__).resolve().parent
root=here.parents[3]
sys.path.insert(0,str(root/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=True)
src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AmmoCartons_20261231/TierExpansionR3')
dest='/Game/Items/AmmoCartons_20261231'
tools=ue.AssetToolsHelpers.get_asset_tools()
lib=ue.MaterialEditingLibrary
eal=ue.EditorAssetLibrary
def save(obj):
    if not obj or not eal.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+str(obj))
def imp(name,suffix,options=None):
    task=ue.AssetImportTask()
    task.filename=str(src/(name+suffix))
    task.destination_path=dest
    task.destination_name=name
    task.automated=True
    task.replace_existing=False
    task.save=False
    if options:task.options=options
    tools.import_asset_tasks([task])
    result=ue.load_asset(dest+'/'+name)
    if not result:raise RuntimeError('Cannot import '+name)
    return result
def create(name,cls,factory):
    a=tools.create_asset(name,dest,cls,factory)
    if not a:raise RuntimeError(name)
    return a
receipt={}
def remember(name,mesh):
    receipt[name]=mesh.get_path_name()
    (here/'published.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')

ue.load_module('StaticMeshEditor')
sub=ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
if sub is None:sub=ue.new_object(ue.StaticMeshEditorSubsystem)
# Prior R2 owns the common paper and foil mask. This batch creates only new children.
parent=eal.load_asset(dest+'/M_Carton')
if not parent:raise RuntimeError('R2 carton master unavailable')
allowed={g['group']+suffix for g in json.loads((here/'tiers.json').read_text(encoding='utf8'))
         for suffix in ('_ap','_p' if g['blue']=='+P' else '_ps')}
rows=[t['id'] for p in json.loads((src/'cartons.json').read_text()) for t in p['tiers']]
if len(rows)!=len(allowed) or set(rows)!=allowed:raise RuntimeError('Unexpected release list')
for uid in rows:
    for prefix in ('SM_', 'T_', 'MI_'):
        if eal.does_asset_exist(dest+'/'+prefix+uid):raise RuntimeError('Refuse overwrite '+prefix+uid)
for pack in json.loads((src/'cartons.json').read_text()):
    for t in pack['tiers']:
        uid=t['id']
        tex=imp('T_'+uid,'.png')
        save(tex)
        mi=create('MI_'+uid,ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew())
        lib.set_material_instance_parent(mi,parent)
        lib.set_material_instance_texture_parameter_value(mi,'Print',tex)
        lib.update_material_instance(mi)
        save(mi)
        opt=ue.FbxImportUI()
        opt.import_mesh=True
        opt.import_materials=False
        opt.import_textures=False
        opt.import_as_skeletal=False
        opt.mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH
        opt.automated_import_should_detect_type=False
        m=opt.static_mesh_import_data
        m.combine_meshes=True
        m.generate_lightmap_u_vs=False
        m.auto_generate_collision=False
        m.normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh=imp('SM_'+uid,'.fbx',opt)
        mesh.set_material(0,mi)
        sub.remove_collisions(mesh)
        sub.add_simple_collisions(mesh,ue.ScriptCollisionShapeType.BOX)
        lod=ue.StaticMeshReductionOptions()
        lod.auto_compute_lod_screen_size=True
        levels=[]
        for r in (1.,.45,.15):
            step=ue.StaticMeshReductionSettings()
            step.percent_triangles=r
            levels.append(step)
        lod.reduction_settings=levels
        sub.set_lods(mesh,lod)
        save(mesh)
        remember(uid,mesh)
ue.log('Saved carton meshes: '+str(len(receipt)))
