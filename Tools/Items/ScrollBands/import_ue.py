"""Import the new UV detail and material variants only. Never change the original mesh."""
from pathlib import Path
import os, json
import unreal as u

if os.environ.get("FPS_BANDS_HEADLESS")!="1":
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
        raise RuntimeError('PIE is active, deferring new material packages.')

project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
config=project/'Tools/Items/ScrollBands/bands.json'
settings=json.loads(config.read_text(encoding='utf-8'))
art=Path(os.environ.get('FPS_BANDS_ART_ROOT','F:/FPSGAMEData/ArtProduction'))
src=art/'SourceAssets/Items/MagicScroll/20261212-Bands'
batch=art/'MagicScroll/20261212-Bands'
batch.mkdir(parents=True,exist_ok=True)
folder='/Game/Items/MagicScroll/Bands'
base='/Game/Items/MagicScroll/magic_scroll/T_magic_scroll_0_'
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
key='FPSScrollBandBatch'
paths=[]
def get(name):
    path=folder+'/'+name
    if not E.does_asset_exist(path):
        return None
    obj=E.load_asset(path)
    if E.get_metadata_tag(obj,key)!=src.name or any(pkg.get_name()==path for pkg in dirty):
        raise RuntimeError('Another author owns '+path)
    return obj

dirty=list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())
def persist(obj):
    E.set_metadata_tag(obj,key,src.name)
    if not E.save_loaded_asset(obj,False):
        raise RuntimeError('Saving '+obj.get_name()+' failed')
    paths.append(obj.get_path_name())
    u.log('SCROLL_BAND_SAVED '+paths[-1])
if not E.does_directory_exist(folder):
    E.make_directory(folder)
name='T_Scroll_Detail'
task=u.AssetImportTask()
task.automated=True
task.filename=str(src/(name+'.png'))
task.destination_path=folder
task.destination_name=name
task.replace_existing=get(name) is not None
task.save=False
tools.import_asset_tasks([task])
detail=E.load_asset(folder+'/'+name)
detail.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
detail.set_editor_property('srgb',False)
detail.set_editor_property('never_stream',False)
persist(detail)
master='M_ScrollBands'
mat=get(master) or tools.create_asset(master,folder,u.Material,u.MaterialFactoryNew())
for node in list(L.get_material_expressions(mat)):
    L.delete_material_expression(mat,node)
mat.set_editor_property('two_sided',False)
mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
def node(kind,x,y,**kw):
    n=L.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y)
    for k,v in kw.items():
        n.set_editor_property(k,v)
    return n
def wire(source,n,socket):
    s,output=source if isinstance(source,tuple) else (source,'')
    if not L.connect_material_expressions(s,output,n,socket):
        raise RuntimeError('Cannot connect '+str(source)+' to '+socket)
def prop(n,out,p):
    if not L.connect_material_property(n,out,getattr(u.MaterialProperty,'MP_'+p)):
        raise RuntimeError('Cannot bind '+p)
def sampler(tex,x,y,kind='MASKS'):
    return node('TextureSample',x,y,texture=tex,sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
def op(kind,a,b,x,y):
    n=node(kind,x,y)
    wire(a,n,'A')
    if isinstance(b,(float,int)):
        n.set_editor_property('const_b',float(b))
    else:
        wire(b,n,'B')
    return n
def sat(a,x,y):
    n=node('Saturate',x,y)
    wire(a,n,'')
    return n
def lerp(a,b,f,x,y):
    n=op('LinearInterpolate',a,b,x,y)
    wire(f,n,'Alpha')
    return n
diff=sampler(E.load_asset(base+'Base_Color'),-2090,-420,'COLOR')
mask=sampler(detail,-2090,110)
tint=node('VectorParameter',-1110,-160,parameter_name='CordColor',default_value=u.LinearColor(.019,.134,.53,1))
amount=node('ScalarParameter',-1780,420,parameter_name='Drawing',default_value=0.)
ink=node('Constant3Vector',-1510,180,constant=u.LinearColor(.13,.102,.083,1))
dye=sat(op('Multiply',op('Subtract',(diff,'B'),(diff,'G'),-1780,-740),63,-1550,-740),-1290,-740)
light=sat(op('Add',op('Multiply',(diff,'B'),23,-1780,-420),.36,-1550,-420),-1290,-420)
braid=op('Add',op('Multiply',(mask,'G'),1.18,-1780,-130),.17,-1550,-130)
value=op('Multiply',light,braid,-1060,-410)
cord=op('Multiply',tint,value,-840,-340)
mark=op('Multiply',(mask,'R'),amount,-1530,430)
dark=op('Multiply',(diff,'RGB'),ink,-1210,140)
paper=lerp((diff,'RGB'),dark,mark,-820,50)
prop(lerp(paper,cord,dye,-420,-260),'','BASE_COLOR')
for i,(label,kind,channel,p) in enumerate([('Normal','NORMAL','RGB','NORMAL'),
        ('Roughness','MASKS','G','ROUGHNESS'),('Metallic','MASKS','B','METALLIC')]):
    prop(sampler(E.load_asset(base+label),-425,110+i*260,kind),channel,p)
L.recompile_material(mat)
persist(mat)
for identifier,spec in settings.items():
    name='MI_'+identifier
    mi=get(name) or tools.create_asset(name,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi,mat)
    L.set_material_instance_vector_parameter_value(mi,'CordColor',u.LinearColor(*spec['color'],1))
    L.set_material_instance_scalar_parameter_value(mi,'Drawing',float(spec['ink']))
    L.update_material_instance(mi)
    persist(mi)
(batch/'import.json').write_text(json.dumps(dict(packages=paths,variants=settings,game_tested=False),
    ensure_ascii=False,indent=2),encoding='utf-8')
u.log('SCROLL_BANDS_COMPLETE '+str(batch/'import.json'))
