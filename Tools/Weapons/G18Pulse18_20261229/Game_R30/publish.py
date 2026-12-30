"""Build the Pulse 18 analytic GPU particle material without touching the R26 source or its textures."""
import os,sys,json,hashlib,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
out=root/'Work'/here.parent.name/here.name
archive=Path(os.getenv('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/here.parent.name/here.name
folder='/Game/Weapons/G18/Pulse18_20261229/Materials'
name='M_P18_IonBurst'
package=folder+'/'+name
ticket=os.environ['FPSGAME_QUEUE_BATCH']
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
src={key:(here/(key+'.hlsl')).read_text(encoding='utf8') for key in ('timing','motion','light')}
code={k:src['timing']+'\n'+src[k] for k in ('motion','light')}
tags={'motion':'P18 | ion trajectories','light':'P18 | particle light response'}
def node(cls,**props):
    obj=L.create_material_expression(m,cls)
    if not obj:raise RuntimeError(str(cls))
    for key,value in props.items():obj.set_editor_property(key,value)
    return obj
def wire(a,b,pin='',socket=''):
    if not L.connect_material_expressions(a,socket,b,pin):raise RuntimeError('Missing input '+pin)
def output(a,slot):
    if not L.connect_material_property(a,'',slot):raise RuntimeError('Material pin '+str(slot))
def custom(key,pins,typ):
    ports=[]
    for label in pins:
        port=u.CustomInput()
        port.set_editor_property('input_name',label)
        ports.append(port)
    part=node(u.MaterialExpressionCustom,description=tags[key],inputs=ports,code=code[key],output_type=typ)
    for label,value in pins.items():wire(value,part,label)
    return part
def mul(a,b):
    n=node(u.MaterialExpressionMultiply)
    wire(a,n,'A')
    wire(b,n,'B')
    return n
def update():
    nodes={}
    stack=[L.get_material_property_input_node(m,prop) for prop in
           (u.MaterialProperty.MP_EMISSIVE_COLOR,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)]
    seen=set()
    while stack:
        part=stack.pop()
        if not part or part.get_path_name() in seen:continue
        seen.add(part.get_path_name())
        if isinstance(part,u.MaterialExpressionCustom):
            nodes[part.get_editor_property('description')]=part
        stack.extend(L.get_inputs_for_material_expression(m,part))
    if not all(k in nodes for k in tags.values()):raise RuntimeError('Foreign graph at '+package)
    original=root/'Content'/(package[6:]+'.uasset')
    dest=archive/'Before'/ticket/original.relative_to(root)
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(original,dest)
    for k,tag in tags.items():nodes[tag].set_editor_property('code',code[k])
def create():
    for k,v in dict(blend_mode=u.BlendMode.BLEND_ALPHA_COMPOSITE,shading_model=u.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,disable_depth_test=False,enable_responsive_aa=True,output_translucent_velocity=False,
        translucency_pass=u.MaterialTranslucencyPass.MTP_AFTER_DOF).items():m.set_editor_property(k,v)
    def scalar(k,x):return node(u.MaterialExpressionScalarParameter,parameter_name=k,default_value=x)
    base=dict(UV=node(u.MaterialExpressionTextureCoordinate),AgeSec=scalar('AgeSec',.09),
              Variant=scalar('Variant',.38),Execution=scalar('Execution',0.),ViewCM=scalar('ViewCM',980.))
    motion=dict(base,HitAxis=node(u.MaterialExpressionVectorParameter,parameter_name='HitAxis',
        default_value=u.LinearColor(0.,0.,1.,1.)),GravityZ=scalar('GravityZ',-980.),Detail=scalar('Detail',1.))
    offsets=custom('motion',motion,u.CustomMaterialOutputType.CMOT_FLOAT3)
    output(offsets,u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    light=dict(base,IonTint=node(u.MaterialExpressionVectorParameter,parameter_name='IonTint',
        default_value=u.LinearColor(.022,.76,1.,1.)),DepthCM=node(u.MaterialExpressionPixelDepth))
    for pin,tex in [('Cloud','T_XM108_BlastSmokeCloud'),('Plasma','T_XM108_FireballPlasma')]:
        texture=E.load_asset('/Game/Weapons/Throwables/VFX/'+tex)
        if not texture:raise RuntimeError(tex)
        light[pin]=node(u.MaterialExpressionTextureObject,texture=texture,
            sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    fields=custom('light',light,u.CustomMaterialOutputType.CMOT_FLOAT4)
    rgb=node(u.MaterialExpressionComponentMask,r=True,g=True,b=True,a=False)
    alpha=node(u.MaterialExpressionComponentMask,r=False,g=False,b=False,a=True)
    wire(fields,rgb)
    wire(fields,alpha)
    contact=node(u.MaterialExpressionDepthFade,fade_distance_default=3.0)
    wire(alpha,contact,'Opacity')
    exposure=node(u.MaterialExpressionEyeAdaptationInverse)
    wire(rgb,exposure,str(L.get_material_expression_input_names(exposure)[0]))
    output(mul(exposure,contact),u.MaterialProperty.MP_EMISSIVE_COLOR)
    output(contact,u.MaterialProperty.MP_OPACITY)
    temporal=node(u.MaterialExpressionTemporalResponsivenessOutput)
    wire(node(u.MaterialExpressionConstant,r=1.),temporal)
    L.layout_material_expressions(m)

exists=E.does_asset_exist(package)
if any(p.get_name()==package for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):
    raise RuntimeError('Dirty material '+package)
m=E.load_asset(package) if exists else u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.Material,u.MaterialFactoryNew())
if not isinstance(m,u.Material):raise RuntimeError(package)
if exists:update()
else:create()
errors=L.recompile_material(m)
if errors:raise RuntimeError(str(errors))
if not E.save_loaded_asset(m,False):raise RuntimeError('Save '+package)
out.mkdir(parents=True,exist_ok=True)
(out/('material-'+ticket+'.json')).write_text(json.dumps(dict(queue=ticket,saved=m.get_path_name(),updated=exists,
    shader_sources={k:hashlib.sha256(v.encode('utf8')).hexdigest()for k,v in src.items()}),indent=2),encoding='utf8')
u.log('P18 R30 saved '+package)
