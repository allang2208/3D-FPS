"""Import the pressure crest and throat only. V5.1 owns the matching attack clips."""
from pathlib import Path
import sys,json,hashlib,os
sys.dont_write_bytecode=True
tools=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(tools/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)

import unreal as u
root=Path(os.getenv('FPSGAME_DATA',(tools.parent/'Content').resolve().parent))
batch='Motion_V5_Phase3_20261230'
src=root/'ArtProduction/SourceAssets/Monsters/BelltailSerpent'/batch
out=root/'ArtProduction/BelltailSerpent'/batch
base='/Game/Monsters/BelltailSerpent'
lib=u.EditorAssetLibrary
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'V4'))
import install_shriek as factory
from install_shriek import ME,material,node,connect,bind,custom,import_surface
factory.CODE=here
ue=u
fx_dest=base+'/Shriek/V5'
names=['M_BT5_RoarCrest','M_BT5_Throat','SM_BT5_RoarCrest','SM_BT5_Throat']
for name in names:
    if lib.does_asset_exist(fx_dest+'/'+name):
        raise RuntimeError('Expected new pressure package '+name)

def surface(is_front):
    m=material(names[0 if is_front else 1],fx_dest)
    for k,v in dict(blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,shading_model=ue.MaterialShadingModel.MSM_UNLIT,
            refraction_method=ue.RefractionMode.RM_INDEX_OF_REFRACTION,refraction_depth_bias=3.,two_sided=True,
            enable_responsive_aa=True,disable_depth_test=False,translucency_pass=ue.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():
        m.set_editor_property(k,v)
    def vec(key,y):
        return node(m,ue.MaterialExpressionVectorParameter,-1460,y,parameter_name=key,
            default_value=ue.LinearColor(0,0,0,0)),'RGBA'
    inputs={'Field':(node(m,ue.MaterialExpressionTextureCoordinate,-1460,-570),''),
            'EyeDistance':(node(m,ue.MaterialExpressionPixelDepth,-1460,-425),'')}
    if is_front:
        inputs.update(AbsPos=(node(m,ue.MaterialExpressionWorldPosition,-1460,-275),''),
                      EyeVector=(node(m,ue.MaterialExpressionCameraVectorWS,-1460,-133),''),
                      SurfaceNormal=(node(m,ue.MaterialExpressionPixelNormalWS,-1460,7),''),
                      Motion=vec('Motion',180),Origin=vec('Origin',385),Bounds=vec('Bounds',610))
        lift=custom(m,'crest_lift.hlsl',ue.CustomMaterialOutputType.CMOT_FLOAT3,{k:inputs[k] for k in ['Field','Motion']})
        bind(lift,ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    else:inputs['Breath']=vec('Breath',-60)
    field=custom(m,'crest.hlsl' if is_front else 'throat.hlsl',ue.CustomMaterialOutputType.CMOT_FLOAT4,inputs)
    rgb=node(m,ue.MaterialExpressionComponentMask,-615,-95,r=True,g=True,b=True,a=False)
    alpha=node(m,ue.MaterialExpressionComponentMask,-615,145,r=False,g=False,b=False,a=True)
    connect(field,rgb);connect(field,alpha)
    inverse=node(m,ue.MaterialExpressionEyeAdaptationInverse,-329,-104)
    connect(rgb,inverse,'LightValueInput')
    bind(inverse,ue.MaterialProperty.MP_EMISSIVE_COLOR)
    fade=node(m,ue.MaterialExpressionDepthFade,-470,138,fade_distance_default=14. if is_front else 7.)
    connect(alpha,fade)
    bind(fade,ue.MaterialProperty.MP_OPACITY)
    strength=node(m,ue.MaterialExpressionMultiply,-350,338,const_b=.014 if is_front else .007)
    ior=node(m,ue.MaterialExpressionAdd,-138,339,const_b=1.)
    connect(fade,strength);connect(strength,ior)
    bind(ior,ue.MaterialProperty.MP_REFRACTION)
    return m

result=dict(batch=batch,gameplay_tested=False,rendered=False)
mats=[surface(True),surface(False)]
for mat in mats:
    error=ME.recompile_material(mat)
    if error:raise RuntimeError(str(error))
meshes=[import_surface(mat,fx_dest,names[2+i],src/'Surface') for i,mat in enumerate(mats)]
result['fx']=[]
result['shaders']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [here/'crest.hlsl',here/'crest_lift.hlsl',here/'throat.hlsl']}
for obj in [*mats,*meshes]:
    if not lib.save_loaded_asset(obj,False):raise RuntimeError(obj.get_path_name())
    result['fx'].append(obj.get_path_name())
    (out/'import.json').write_text(json.dumps(result,indent=2),encoding='utf8')
u.log('BELLTAIL_V5_PRESSURE_SAVED '+str(len(result['fx'])))
