"""Publish the four V4 K drum materials in a single queued asset session."""
from pathlib import Path
import hashlib, json, sys
sys.dont_write_bytecode=True
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
sys.path.insert(0,str(here))
from install_shriek import DATA, ME, LIB, material, node, custom, connect, bind

output=DATA/'ArtProduction/BelltailSerpent/DrumResonanceR3_20261229'
output.mkdir(exist_ok=True,parents=True)
dest='/Game/Monsters/BelltailSerpent/TailDrum'
specs=[
 ('Wave','drum_wave_r3.hlsl',['Ridge','Limits'],5.),
 ('BellDial','drum_dial_r3.hlsl',['Lens','Across','Above'],8.),
 ('Bronze','drum_bronze_r3.hlsl',['Lens','Facing','Observer'],0.),
 ('Seal','drum_seal_r3.hlsl',['Lens','Limits'],2.5)]
def build(tag,src,extra,fade):
    m=material('M_Belltail_'+tag+'R3',dest)
    for key,val in dict(blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_UNLIT,
        two_sided=(tag!='Bronze'),enable_responsive_aa=True,disable_depth_test=False,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():m.set_editor_property(key,val)
    inputs={}
    plain={'EyeDistance':u.MaterialExpressionPixelDepth,'AbsPos':u.MaterialExpressionWorldPosition,
           'Ridge':u.MaterialExpressionTextureCoordinate,'Facing':u.MaterialExpressionPixelNormalWS,
           'Observer':u.MaterialExpressionCameraVectorWS}
    for i,k in enumerate(['EyeDistance','AbsPos','Pulse','Style']+extra):
        y=-530+183*i
        if k in plain: inputs[k]=(node(m,plain[k],-1440,y),'')
        else: inputs[k]=(node(m,u.MaterialExpressionVectorParameter,-1440,y,parameter_name=k,
                         default_value=u.LinearColor(0,0,0,0)),'RGBA')
    shader=custom(m,src,u.CustomMaterialOutputType.CMOT_FLOAT4,inputs)
    rgb=node(m,u.MaterialExpressionComponentMask,-610,-100,r=True,g=True,b=True,a=False)
    alpha=node(m,u.MaterialExpressionComponentMask,-610,156,r=False,g=False,b=False,a=True)
    connect(shader,rgb);connect(shader,alpha)
    inv=node(m,u.MaterialExpressionEyeAdaptationInverse,-355,-122)
    connect(rgb,inv,'LightValueInput')
    bind(inv,u.MaterialProperty.MP_EMISSIVE_COLOR)
    if fade:
        z=node(m,u.MaterialExpressionDepthFade,-350,170,fade_distance_default=fade)
        connect(alpha,z);alpha=z
    bind(alpha,u.MaterialProperty.MP_OPACITY)
    if tag=='Wave':
        wpo=custom(m,'drum_spray_r3.hlsl',u.CustomMaterialOutputType.CMOT_FLOAT3,
                   {k:inputs[k] for k in ('Ridge','Style','Pulse')})
        bind(wpo,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    errors=ME.recompile_material(m)
    if errors: raise RuntimeError(str(errors))
    return m
for tag,_,_,_ in specs:
    if LIB.does_asset_exist(dest+'/M_Belltail_'+tag+'R3'):
        raise RuntimeError('Refusing to replace a previous drum release')
created=[build(*args) for args in specs]
record=dict(saved=[],compiled_for_game=False,rendered=False,tested=False,
            code={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),*here.glob('drum_*_r3.hlsl')]})
for m in created:
    if not LIB.save_loaded_asset(m,False): raise RuntimeError(m.get_path_name())
    record['saved'].append(m.get_path_name())
    (output/'materials.json').write_text(json.dumps(record,indent=2),encoding='utf8')
u.log('BELLTAIL_DRUM_R3 '+json.dumps(record))
