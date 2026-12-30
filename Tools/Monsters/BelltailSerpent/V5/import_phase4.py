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
batch='Motion_V5_Phase4_20261230'
src=root/'ArtProduction/SourceAssets/Monsters/BelltailSerpent'/batch/'FBX/Animations'
out=root/'ArtProduction/BelltailSerpent'/batch
dest='/Game/Monsters/BelltailSerpent/Animations/V5'
base='/Game/Monsters/BelltailSerpent'
lib=u.EditorAssetLibrary
items=json.loads((src/'belltail_anim_contract.json').read_bytes())['clips']
expected={'A_BT5_'+key for key in ['HitReact','Pushback','IdleToStun','Stun','Stun_WeakpointOpen','StunToIdle','Death']}
if len(items)!=7 or {item['name'] for item in items}!=expected:
    raise RuntimeError('Expected the seven V5 reactions')
for item in items:
    if not item['name'].startswith('A_BT5_') or lib.does_asset_exist(dest+'/'+item['name']):
        raise RuntimeError('Expected fresh V5 package for '+item['name'])
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'V4'))
import install_shriek as factory
from install_shriek import ME,material,node,connect,bind,custom,import_surface
factory.CODE=here
ue=u
fx_dest=base+'/TailDrum/V5'
names=['M_BT5_GoldCharge','SM_BT5_GoldCapsule']
for name in names:
    if lib.does_asset_exist(fx_dest+'/'+name):
        raise RuntimeError('Expected new pressure package '+name)

def surface():
    m=material(names[0],fx_dest)
    for k,v in dict(blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,shading_model=ue.MaterialShadingModel.MSM_UNLIT,
            used_with_instanced_static_meshes=True,two_sided=False,enable_responsive_aa=True,
            disable_depth_test=False,translucency_pass=ue.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():
        m.set_editor_property(k,v)
    inputs={'Field':(node(m,ue.MaterialExpressionTextureCoordinate,-1460,-570),''),
            'EyeDistance':(node(m,ue.MaterialExpressionPixelDepth,-1460,-425),''),
            'EyeVector':(node(m,ue.MaterialExpressionCameraVectorWS,-1460,-223),''),
            'SurfaceNormal':(node(m,ue.MaterialExpressionPixelNormalWS,-1460,-77),''),
            'Pulse':(node(m,ue.MaterialExpressionVectorParameter,-1460,150,parameter_name='Pulse',
                          default_value=ue.LinearColor(.5,.5,0.,1.)),'RGBA')}
    field=custom(m,'gold_charge.hlsl',ue.CustomMaterialOutputType.CMOT_FLOAT4,inputs)
    rgb=node(m,ue.MaterialExpressionComponentMask,-615,-95,r=True,g=True,b=True,a=False)
    alpha=node(m,ue.MaterialExpressionComponentMask,-615,145,r=False,g=False,b=False,a=True)
    connect(field,rgb);connect(field,alpha)
    inverse=node(m,ue.MaterialExpressionEyeAdaptationInverse,-329,-104)
    connect(rgb,inverse,'LightValueInput')
    bind(inverse,ue.MaterialProperty.MP_EMISSIVE_COLOR)
    fade=node(m,ue.MaterialExpressionDepthFade,-420,138,fade_distance_default=3.)
    connect(alpha,fade)
    bind(fade,ue.MaterialProperty.MP_OPACITY)
    return m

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
mats=[surface()]
for mat in mats:
    error=ME.recompile_material(mat)
    if error:raise RuntimeError(str(error))
meshes=[import_surface(mats[0],fx_dest,names[1],src.parents[1]/'Surface')]
if not u.PoisonMaggotMonster.compile_material_assets(mats):
    raise RuntimeError('Failed to finish the rendering build')
result['fx']=[]
result['shaders']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [here/'gold_charge.hlsl']}
for obj in [*mats,*meshes]:
    if not lib.save_loaded_asset(obj,False):raise RuntimeError(obj.get_path_name())
    result['fx'].append(obj.get_path_name())
    (out/'import.json').write_text(json.dumps(result,indent=2),encoding='utf8')
for seq,item in assets:
    if not lib.save_loaded_asset(seq,False):raise RuntimeError(seq.get_path_name())
    result['saved'].append(dict(package=seq.get_path_name(),fbx_sha256=hashlib.sha256((src/item['fbx']).read_bytes()).hexdigest()))
    (out/'import.json').write_text(json.dumps(result,indent=2),encoding='utf8')
u.log('BELLTAIL_V5_PHASE4_SAVED '+str(len(assets)))
