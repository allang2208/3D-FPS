import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import import_chest_serpent_ue5 as src
root=src.SRC_ROOT/'V14_20261219'
sk=src.must_load(src.DST_MESH+'/SK_ChestSerpent')
u,TOOLS,DST_MESH=src.u,src.TOOLS,src.DST_MESH
lod0_fbx=root/'Exports/Character/SK_ChestSerpent_LOD0.fbx'
opts = u.FbxImportUI()
opts.automated_import_should_detect_type = False
opts.import_mesh = True
opts.import_as_skeletal = True
opts.import_animations = False
opts.import_materials = False
opts.import_textures = False
opts.create_physics_asset = False
opts.skeleton = sk.get_editor_property('skeleton')
opts.physics_asset = sk.get_editor_property('physics_asset')
opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH

sd = opts.skeletal_mesh_import_data
for k, v in (
    ("import_mesh_lods", False),
    ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
    ("use_t0_as_ref_pose", True),
    ("preserve_smoothing_groups", True),
    ("convert_scene", True),
    ("convert_scene_unit", False),
    ("import_uniform_scale", 1.0),
):
    try:
        sd.set_editor_property(k, v)
    except Exception:
        pass

task = u.AssetImportTask()
task.filename = str(lod0_fbx)
task.destination_path = DST_MESH
task.destination_name = "SK_ChestSerpent"
task.replace_existing = True
task.automated = True
task.save = False
task.options = opts
TOOLS.import_asset_tasks([task])

if not task.imported_object_paths:
    raise RuntimeError('FBX base import failed')
sk=src.must_load(src.DST_MESH+'/SK_ChestSerpent')
for i in (1,2):
    f=root/'Exports/Character'/f'SK_ChestSerpent_LOD{i}.fbx'
    if not src.SK_SUB.import_lod(sk,i,str(f)):
        raise RuntimeError(str(f))


src.save_strict(sk,'V14 mesh')
import json
src.ANIM_EXP_DIR=root/'Exports/Animations'
receipt=dict(mesh=sk.get_path_name(),textures=[],actions=[])
for part,kinds in [('Chest',('BC','ORM')),('OralFlesh',('BC','N','ORM'))]:
    for kind in kinds:
        key='T_ChestSerpent_'+part+'_'+kind
        tex=src.import_texture(root/'Textures'/(key+'.png'),key,kind)
        receipt['textures'].append(tex.get_path_name())
for name in ('A_ChestSerpent_TailSweep','A_ChestSerpent_GroundSlam'):
    info=src.import_anim(name,sk.get_editor_property('skeleton'),sk)
    anim=src.must_load(src.DST_ANIM+'/'+name)
    # Motion belongs to the visual skeleton only. Never drive the capsule on these clips.
    anim.set_editor_property('enable_root_motion',False)
    anim.set_editor_property('force_root_lock',False)
    src.save_strict(anim,name)
    receipt['actions'].append(info)
(root/'ue_import.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
u.log_warning('[V14_RECEIPT] '+str(receipt['actions']))
