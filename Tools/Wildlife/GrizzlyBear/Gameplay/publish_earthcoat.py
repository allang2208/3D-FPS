"""R12: keep the R2 sources and R7 corpse deformed normals intact. Bind both R7 slots together."""
from pathlib import Path
import os,sys,json,shutil
import unreal as u
project=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(project/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
base='/Game/Monsters/Wildlife/GrizzlyBear'
dest=base+'/R12'
src=Path(os.environ['FPS_BEAR_R12'])
if src.name!='R12' or src.parent.name!='GrizzlyBear':raise RuntimeError('Unexpected bake source')
backup=src/'Before'
backup.mkdir(exist_ok=True)
E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
info={'batch':os.environ['FPSGAME_QUEUE_BATCH'],'desaturation':.18,'mud':.84,'saved':[],'slots':[],'complete':False}
def record():
    (src/'earthcoat.json').write_text(json.dumps(info,indent=2),encoding='utf8')
def save(obj):
    if not E.save_loaded_asset(obj, False):raise RuntimeError('Save failed '+obj.get_path_name())
    info['saved'].append(obj.get_path_name())
    record()
def make(mat,kind,x,y):
    return L.create_material_expression(mat,kind,x,y)
def wire(a,out,b,pin):
    if not L.connect_material_expressions(a,out,b,pin):
        raise RuntimeError('Material pin '+pin+' on '+b.get_name())
def custom(mat,label,inputs,code,x,y,channels):
    node=make(mat,u.MaterialExpressionCustom,x,y)
    node.set_editor_property('description',label)
    node.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(channels)))
    pins=[]
    for name,a,out in inputs:
        p=u.CustomInput()
        p.set_editor_property('input_name',name);pins.append(p)
    node.set_editor_property('inputs',pins)
    node.set_editor_property('code',code)
    for name,a,out in inputs:wire(a,out,node,name)
    return node
def scalar(mat,name,value,y):
    s=make(mat,u.MaterialExpressionScalarParameter,-780,y)
    s.set_editor_property('parameter_name',name)
    s.set_editor_property('default_value',value)
    return s
def connect(mat,expr,prop,sub,pin):
    ok=L.connect_material_property(expr,'',prop)
    for node in sub:
        if pin=='BaseColor':
            if not any(L.connect_material_expressions(expr,'',node,q) for q in ['BaseColor','Base Color']):raise RuntimeError('Substrate colour')
        else:wire(expr,'',node,pin)
    if not ok and not sub:raise RuntimeError('No output for '+pin)
def surface(old,dead,tex):
    path=dest+('/M_GrizzlyEarth_Corpse' if dead else '/M_GrizzlyEarth')
    mat=E.duplicate_asset(old.get_path_name(),path)
    if not mat:raise RuntimeError('Duplicate failed')
    nodes=L.get_material_expressions(mat)
    bc=next(x for x in nodes if isinstance(x,u.MaterialExpressionTextureSample) and x.get_editor_property('texture').get_name()=='T_GrizzlyBear_BC')
    rough=next(x for x in nodes if isinstance(x,u.MaterialExpressionClamp))
    sub=[x for x in nodes if isinstance(x,u.MaterialExpressionSubstrateShadingModels)]
    mask=make(mat,u.MaterialExpressionTextureSample,-1290,720)
    mask.set_editor_property('texture',tex)
    mask.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    sat=scalar(mat,'FurDesaturation',.18,600)
    mud=scalar(mat,'PawSoil',.84,790)
    colour=custom(mat,'R12  Forest soil on paw UVs',
        [('Fur',bc,'RGB'),('EarthMask',mask,'RGB'),('Fade',sat,''),('Amount',mud,'')],'''
float l=dot(Fur,float3(0.2126,0.7152,0.0722));
float3 hair=lerp(Fur,l.xxx,saturate(Fade));
float crust=EarthMask.g;
float3 earth=lerp(float3(.044,.027,.016),float3(.163,.110,.067),crust);
earth*=lerp(.62,1.27,EarthMask.b)*lerp(.68,1.26,saturate(l*6.5));
return lerp(hair,earth,saturate(Amount*EarthMask.r));
''',-90,-360,3)
    gloss=custom(mat,'R12  Damp deposits and dried grit',
        [('FurRough',rough,''),('EarthMask',mask,'RGB'),('Amount',mud,'')],'''
float r=lerp(.44,.88,EarthMask.g)+.075*(EarthMask.b-.5);
return lerp(FurRough,r,saturate(Amount*EarthMask.r));
''',-10,480,1)
    connect(mat,colour,u.MaterialProperty.MP_BASE_COLOR,sub,'BaseColor')
    connect(mat,gloss,u.MaterialProperty.MP_ROUGHNESS,sub,'Roughness')
    errors=L.recompile_material(mat)
    if errors:raise RuntimeError(str(errors))
    return mat
meshes=[]
for item in ['R7/SK_GrizzlyCombat','R7/SoftBody/SK_GrizzlyCorpse']:
    p=base+'/'+item
    obj=u.load_asset(p)
    slots=list(obj.get_editor_property('materials'))
    if len(slots)!=1:raise RuntimeError('Unexpected slots on '+p)
    old=slots[0].get_editor_property('material_interface')
    if not isinstance(old,u.Material) or not old.get_path_name().startswith(base+'/R'):raise RuntimeError('Unexpected bear surface')
    file=project/'Content'/(p[6:]+'.uasset')
    for suffix in ['.uasset','.uexp','.ubulk','.uptnl']:
        orig=file.with_suffix(suffix)
        if orig.is_file():
            to=backup/orig.name
            if to.exists():raise RuntimeError('A previous snapshot already exists, review before proceeding')
            shutil.copy2(orig,to)
    meshes.append((obj,old))
    info['slots'].append({'mesh':p,'before':old.get_path_name()})
record()
if E.does_directory_exist(dest) and E.list_assets(dest,True,False):raise RuntimeError('Destination not empty')
E.make_directory(dest)
name='T_Grizzly_SoilMask'
task=u.AssetImportTask()
for k,v in dict(filename=str(src/(name+'.png')),destination_path=dest,destination_name=name,automated=True,
                replace_existing=False,save=False).items():task.set_editor_property(k,v)
tools.import_asset_tasks([task])
tex=u.load_asset(dest+'/'+name)
if not tex:raise RuntimeError('Texture import failed')
for k,v in dict(srgb=False,never_stream=False,max_texture_size=2048,
                compression_settings=u.TextureCompressionSettings.TC_MASKS,
                lod_group=u.TextureGroup.TEXTUREGROUP_CHARACTER).items():tex.set_editor_property(k,v)
new=[surface(old,bool(i),tex) for i,(_,old) in enumerate(meshes)]
u.SystemLibrary.execute_console_command(None,'Editor.AsyncAssetCompilationFinishAll')
for obj in [tex]+new:save(obj)
for i,(mesh,old) in enumerate(meshes):
    slots=list(mesh.get_editor_property('materials'))
    slots[0].set_editor_property('material_interface',new[i])
    mesh.set_editor_property('materials',slots)
    save(mesh)
    info['slots'][i]['after']=new[i].get_path_name()
info['complete']=True
record()
u.log('GRIZZLY_R12_SURFACE_SAVED '+str(info['saved']))
