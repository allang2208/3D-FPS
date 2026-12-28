"""Unreal scene-independent weather material and the R12 head mesh, in the garment publisher context."""
from pathlib import Path
import json
folder=dest+'/Materials'
if not E.does_directory_exist(folder):E.make_directory(folder)
source=P/'Tools/GarmentLab/Afternoon/Sky'
shader=source/'Weather.ush'
if lantern_batch:shader=src/'Author/Weather.ush'
design=json.loads((src/'Author/design.json').read_bytes())
def texture(key,path,linear):
    stamp=sha(path)
    name='T_Aft_'+key
    prior_tex=prior(folder+'/'+name,stamp)
    if prior_tex:return prior_tex
    task=u.AssetImportTask()
    task.filename=str(path);task.destination_path=folder;task.destination_name=name
    task.automated=True;task.save=False;task.replace_existing=False
    A.import_asset_tasks([task])
    tex=load(folder+'/'+name)
    tex.set_editor_property('srgb',not linear)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS if linear else u.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property('compression_no_alpha',True)
    tex.set_editor_property('never_stream',False)
    if not linear:
        tex.set_editor_property('power_of_two_mode',u.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        for key in ('address_x','address_y'):tex.set_editor_property(key,u.TextureAddress.TA_CLAMP)
    return save(tex,stamp)
def newmat(name):
    obj=A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    if not obj:raise RuntimeError(name)
    obj.set_editor_property('used_with_skeletal_mesh',True)
    return obj
def node(mat,kind,x,y,**kwargs):
    entry=L.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y)
    for k,v in kwargs.items():entry.set_editor_property(k,v)
    return entry
def plug(item,attr):
    if not L.connect_material_property(item,'',getattr(u.MaterialProperty,'MP_'+attr)):raise RuntimeError('Output '+attr)
def finish_material(m,stamp):
    L.layout_material_expressions(m)
    if L.recompile_material(m):raise RuntimeError('Failed to compile '+m.get_name())
    return save(m,stamp)
def window():
    # Preserve a clear central view. The polished lip picks up light at glancing angles.
    name='M_Aft_SkyLens';stamp=owner+'-optics-1'
    old=prior(folder+'/'+name,stamp)
    if old:return old
    m=newmat(name)
    m.set_editor_property('two_sided',False)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    plug(node(m,'Constant3Vector',-680,-390,constant=u.LinearColor(.36,.64,.83,1.)),'BASE_COLOR')
    plug(node(m,'Constant',-480,60,r=.083 if lantern_batch else .066),'ROUGHNESS')
    plug(node(m,'Constant',-480,-130,r=.61),'SPECULAR')
    f=node(m,'Fresnel',-740,280,base_reflect_fraction=.057 if lantern_batch else .038,exponent=3.65)
    if lantern_batch:
        attenuation=node(m,'Multiply',-440,310,const_b=.58)
        if not L.connect_material_expressions(f,'',attenuation,'A'):raise RuntimeError('Optical edge')
        f=attenuation
    plug(f,'OPACITY')
    return finish_material(m,stamp)
def paper_folds():
    name='M_Aft_CreasedPaper';stamp=owner+'-boat'
    old=prior(folder+'/'+name,stamp)
    if old:return old
    m=newmat(name)
    m.set_editor_property('two_sided',True)
    def wire(a,b,pin=''):
        if not L.connect_material_expressions(a,'',b,pin):raise RuntimeError('Fold '+pin)
    uv=node(m,'TextureCoordinate',-1060,240)
    ridge=node(m,'ComponentMask',-830,240,r=False,g=True,b=False,a=False)
    wire(uv,ridge)
    light=node(m,'Constant3Vector',-860,-18,constant=u.LinearColor(.985,.978,.91,1.))
    shadow=node(m,'Constant3Vector',-860,-195,constant=u.LinearColor(.071,.154,.27,1.))
    mix=node(m,'LinearInterpolate',-545,-83)
    wire(shadow,mix,'A');wire(light,mix,'B');wire(ridge,mix,'Alpha')
    plug(mix,'BASE_COLOR')
    plug(node(m,'Constant',-368,110,r=.82),'ROUGHNESS')
    glow=node(m,'Multiply',-302,310,const_b=.39)
    wire(mix,glow,'A');plug(glow,'EMISSIVE_COLOR')
    return finish_material(m,stamp)
def screen():
    ocean=texture('SkySea',src/'Source/Sea.png',False)
    field=texture('SkyField',out/'WeatherField.png',True)
    name='M_Aft_Weather';stamp=sha(shader)
    old=prior(folder+'/'+name,stamp)
    if old:return old
    obj=newmat(name)
    obj.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    obj.set_editor_property('two_sided',False)
    args={'WindowUV':node(obj,'TextureCoordinate',-1110,-710),
          'SkyTime':node(obj,'Time',-1110,-523),
          'SeaMap':node(obj,'TextureObjectParameter',-1110,-370,parameter_name='Seascape',texture=ocean,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR),
          'FieldMap':node(obj,'TextureObjectParameter',-1110,-65,parameter_name='WeatherField',texture=field,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)}
    for i,(key,default,limit) in enumerate([
        ('Emotion',0.,4.),('PreviousEmotion',0.,4.),('EmotionBlend',1.,1.),('Intensity',1.,1.),
        ('Speed',1.,3.),('Glow',1.12,4.),('Hologram',.66,1.),('StormLight',.62,1.)]):
        args[key]=node(obj,'ScalarParameter',-1110,215+155*i,parameter_name=key,
                       default_value=default,slider_min=0.,slider_max=limit,
                       group='01 Emotion' if i<4 else '02 Projection')
    inputs=[]
    for k in args:
        inp=u.CustomInput();inp.set_editor_property('input_name',k);inputs.append(inp)
    custom=node(obj,'Custom',-510,-200,description='Afternoon | Weather over water',
                output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,code=shader.read_text(encoding='utf-8'),inputs=inputs)
    for k,expr in args.items():
        if not L.connect_material_expressions(expr,'',custom,k):raise RuntimeError('Input '+k)
    plug(custom,'EMISSIVE_COLOR')
    return finish_material(obj,stamp)
def instance(master,mode):
    name='MI_Aft_'+mode['key'];stamp=sha(shader)+'-'+str(mode['id'])
    old=prior(folder+'/'+name,stamp)
    if old:return old
    obj=A.create_asset(name,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(obj,master)
    for key,v in [('Emotion',float(mode['id'])),('PreviousEmotion',float(mode['id'])),('EmotionBlend',1.)]:
        L.set_material_instance_scalar_parameter_value(obj,key,v)
    L.update_material_instance(obj)
    return save(obj,stamp,emotion=mode['key'])
# R6 wool and R2 metal and paper are the established materials for this outfit.
hood=surface('Hood') if lantern_batch else load('/Game/Characters/Afternoon/Garments/R6/Materials/M_Aft_Hood')
brass=load('/Game/Characters/Afternoon/Heads/R2/Materials/M_Aft_ChasedBrass')
paper=paper_folds() if lantern_batch else load('/Game/Characters/Afternoon/Heads/R2/Materials/M_Aft_FoldedPaper')
master=screen()
moods=[instance(master,k)for k in design['moods']]
glass=window()
publish('Hood',[hood,brass,moods[0],paper,glass],['Indigo','Brass','Weather','Paper','Glass'])
edition='Wisp' if wisp_batch else ('Lantern' if lantern_batch else 'Sky')
(batch/'moods.json').write_text(json.dumps(dict(mesh=dest+'/SK_Afternoon_Hood_'+edition+'_Kaitlin',
    body=dest+'/SK_Afternoon_Traveler_'+edition+'_Kaitlin' if lantern_batch else '/Game/Characters/Afternoon/Garments/R6/SK_Afternoon_Traveler_Shell_Kaitlin',
    slot=2,slot_name='Weather',parent=master.get_path_name(),
    variants=[dict(**m,instance=mi.get_path_name()) for m,mi in zip(design['moods'],moods)]),indent=2,ensure_ascii=False),'utf8')
