"""Pulse-18 overload. Author the dedicated 3D impact material. No changes to donor assets."""
from pathlib import Path
import sys,shutil,json
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
src=Path(__file__).resolve().parent
out=root/'Work/G18Pulse18_20261229/Game_R24'
archive=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18Pulse18_20261229/Game_R24')/'Before'
package='/Game/Weapons/G18/Pulse18_20261229'
world=package+'/Materials/M_P18_PlasmaBloom'
L=u.MaterialEditingLibrary
E=u.EditorAssetLibrary
def existing(path):
    old=root/'Content'/(path[6:]+'.uasset')
    backup=archive/old.relative_to(root)
    if not backup.exists():
        backup.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(old,backup)
    m=E.load_asset(path)
    if not isinstance(m,u.Material):raise RuntimeError(path)
    return m

def update(m,name,code):
    # Components retain their master materials. Keep existing graphs alive.
    seen=set()
    todo=[L.get_material_property_input_node(m,u.MaterialProperty.MP_EMISSIVE_COLOR)]
    while todo:
        n=todo.pop()
        if not n or n.get_path_name() in seen:continue
        seen.add(n.get_path_name())
        if isinstance(n,u.MaterialExpressionCustom) and n.get_editor_property('description')==name:
            n.set_editor_property('code',code)
            return
        todo.extend(L.get_inputs_for_material_expression(m,n))
    raise RuntimeError('Expected material node '+name)

def read(name):return (src/name).read_text(encoding='utf8')
def link(a,b,pin='',socket=''):
    if not L.connect_material_expressions(a,socket,b,pin):raise RuntimeError('Unbound '+pin)
def author():
    tag='Pulse 18 | entrained plasma and motes'
    # Rebuilding the original graph must include the contact-fold branch
    # consumed by the R26 runtime geometry.
    shader=(src.parent/'Game_R26'/'pulse_plasma.hlsl').read_text(encoding='utf8')
    if E.does_asset_exist(world):
        m=existing(world)
        update(m,tag,shader)
        return m
    folder,name=world.rsplit('/',1)
    m=u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    if not m:raise RuntimeError(world)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('disable_depth_test',False)
    m.set_editor_property('enable_responsive_aa',True)
    m.set_editor_property('translucency_pass',u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    def expr(cls,x,y):return L.create_material_expression(m,cls,x,y)
    pins={'UV':expr(u.MaterialExpressionTextureCoordinate,-1220,-540),
          'SceneDepthCM':expr(u.MaterialExpressionPixelDepth,-1220,-380)}
    tint=expr(u.MaterialExpressionVectorParameter,-1220,-240)
    tint.set_editor_property('parameter_name','ExplosionTint')
    tint.set_editor_property('default_value',u.LinearColor(.03,.87,1.,1.))
    pins['ExplosionTint']=tint
    # Linear data; share the cooked donor textures and leave their import settings alone.
    for i,(pin,path,masks) in enumerate([
        ('Atlas','/Game/Skills/FireMagic20260921/MeteorCombustionV6/T_MeteorImpactFields',True),
        ('Cloud','/Game/Weapons/Throwables/VFX/T_XM108_BlastSmokeCloud',False),
        ('Plasma','/Game/Weapons/Throwables/VFX/T_XM108_FireballPlasma',False)]):
        tex=E.load_asset(path)
        if not tex:raise RuntimeError(path)
        obj=expr(u.MaterialExpressionTextureObject,-1500,350+185*i)
        obj.set_editor_property('texture',tex)
        obj.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS if masks else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        pins[pin]=obj
    for j,k in enumerate(['AgeSec','LayerKind','Execution','Variant']):
        n=expr(u.MaterialExpressionScalarParameter,-1220,40+160*j)
        n.set_editor_property('parameter_name',k)
        n.set_editor_property('default_value',0.)
        pins[k]=n
    core=expr(u.MaterialExpressionCustom,-870,-230)
    core.set_editor_property('description',tag)
    core.set_editor_property('code',shader)
    core.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT4)
    ports=[]
    for k in pins:
        port=u.CustomInput()
        port.set_editor_property('input_name',k)
        ports.append(port)
    core.set_editor_property('inputs',ports)
    for k,n in pins.items():link(n,core,k)
    for channel,prop in enumerate((u.MaterialProperty.MP_EMISSIVE_COLOR,u.MaterialProperty.MP_OPACITY)):
        mask=expr(u.MaterialExpressionComponentMask,-540,-220+channel*240)
        for c in 'rgba':mask.set_editor_property(c,(c=='a')==bool(channel))
        link(core,mask)
        if not channel:
            final=expr(u.MaterialExpressionMultiply,-170,-220)
            link(mask,final,'A')
            link(expr(u.MaterialExpressionEyeAdaptationInverse,-450,-420),final,'B')
        else:
            final=expr(u.MaterialExpressionDepthFade,-170,40)
            final.set_editor_property('fade_distance_default',3.25)
            link(mask,final,'Opacity')
        if not L.connect_material_property(final,'',prop):raise RuntimeError(str(prop))
    tr=expr(u.MaterialExpressionTemporalResponsivenessOutput,-130,240)
    val=expr(u.MaterialExpressionConstant,-450,240)
    val.set_editor_property('r',1.)
    link(val,tr)
    L.layout_material_expressions(m)
    return m
overload=author()
L.recompile_material(overload)
if not E.save_loaded_asset(overload,False):raise RuntimeError(overload.get_path_name())
(out/'saved.json').write_text(json.dumps({'saved':overload.get_path_name(),'source':'pulse_plasma.hlsl'},indent=2),encoding='utf8')
