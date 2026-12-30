"""Single queued AnimSequence import against the live 36-bone Belltail skeleton."""
from pathlib import Path
import sys,json,hashlib,os
sys.dont_write_bytecode=True
tools=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(tools/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)

import unreal as u
root=Path(os.getenv('FPSGAME_DATA',(tools.parent/'Content').resolve().parent))
batch='CombatAlignment_20261230'
src=root/'ArtProduction/SourceAssets/Monsters/BelltailSerpent'/batch/'FBX/Animations'
out=root/'ArtProduction/BelltailSerpent'/batch
dest='/Game/Monsters/BelltailSerpent/Animations/V5'
base='/Game/Monsters/BelltailSerpent'
lib=u.EditorAssetLibrary
items=json.loads((src/'belltail_anim_contract.json').read_bytes())['clips']
expected={'A_BT5_Awaken'}
if len(items)!=1 or {item['name'] for item in items}!=expected:
    raise RuntimeError('Expected the V5 entry clip')
for item in items:
    if not item['name'].startswith('A_BT5_') or lib.does_asset_exist(dest+'/'+item['name']):
        raise RuntimeError('Expected fresh V5 package for '+item['name'])
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
sk=u.load_asset(base+'/SK_BelltailSerpent').get_editor_property('skeleton')
result=dict(batch=batch,skeleton=sk.get_path_name(),saved=[],gameplay_tested=False,rendered=False)
assets=[]
for item in items:
    task=u.AssetImportTask()
    task.destination_name=item['name']
    task.destination_path=dest
    task.filename=str(src/item['fbx'])
    task.automated=True
    task.save=False
    task.replace_existing=False
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh=False
    opts.import_animations=True
    opts.import_materials=False
    opts.import_textures=False
    opts.skeleton=sk
    cfg=opts.anim_sequence_import_data
    for k,v in dict(animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        use_default_sample_rate=False,custom_sample_rate=60,remove_redundant_keys=False,import_bone_tracks=True,
        convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.).items():
        cfg.set_editor_property(k,v)
    task.factory=u.FbxFactory()
    task.options=opts
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    seq=u.load_asset(dest+'/'+item['name'])
    if not isinstance(seq,u.AnimSequence):raise RuntimeError(str(task.imported_object_paths))
    assets.append((seq,item))
for seq,item in assets:
    if not lib.save_loaded_asset(seq,False):raise RuntimeError(seq.get_path_name())
    result['saved'].append(dict(package=seq.get_path_name(),fbx_sha256=hashlib.sha256((src/item['fbx']).read_bytes()).hexdigest()))
    (out/'import.json').write_text(json.dumps(result,indent=2),encoding='utf8')
u.log('BELLTAIL_V5_AWAKEN_SAVED '+str(len(assets)))
# Capture the newly saved clip for the same requested motion alignment audit.
opts=u.AnimPoseEvaluationOptions()
opts.optional_skeletal_mesh=u.load_asset(base+'/SK_BelltailSerpent')
opts.incorporate_root_motion_into_pose=False
ext=u.AnimPoseExtensions
result=[]
for i in range(151):
    pose=ext.get_anim_pose_at_time(seq,min(i/60.,seq.get_play_length()),opts)
    row={}
    for key,bone in [('head','head'),('hammer','tail_hammer'),('tip','tail_hammer_tip'),
                     ('throat','throat_core'),('neck','neck_collar'),('belly','abdomen_05')]:
        p=ext.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD).translation
        row[key]=[p.y,-p.x,p.z]
    result.append(row)
(out/'awaken.json').write_text(json.dumps(result),encoding='utf8')
