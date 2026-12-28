"""Entry from the paired native garment publisher. Preserve the supplied glTF texture bytes."""
def image(name,path,compression=0,gl=False):
    stamp=sha(path)
    folder=dest+'/Materials'
    key='T_Aft_'+name;ref=folder+'/'+key
    previous=prior(ref,stamp)
    if previous:return previous
    job=u.AssetImportTask()
    job.filename=str(path);job.destination_path=folder;job.destination_name=key
    job.automated=True;job.save=False;job.replace_existing=False
    A.import_asset_tasks([job]);tex=load(ref)
    kind=[u.TextureCompressionSettings.TC_DEFAULT,u.TextureCompressionSettings.TC_NORMALMAP,u.TextureCompressionSettings.TC_MASKS][compression]
    tex.set_editor_property('compression_settings',kind)
    tex.set_editor_property('srgb',compression==0)
    tex.set_editor_property('never_stream',False)
    tex.set_editor_property('compression_no_alpha',True)
    if compression==1:tex.set_editor_property('flip_green_channel',gl)
    if name=='Sea':
        tex.set_editor_property('power_of_two_mode',u.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
        for k in ['address_x','address_y']:tex.set_editor_property(k,u.TextureAddress.TA_CLAMP)
    return save(tex,stamp)

def authored(label,values,metal=0.,roughness=.42,gloss=.5,emissive=0.,lens=False,dragon=False):
    name='M_Aft_'+label;folder=dest+'/Materials';ref=folder+'/'+name
    stamp=owner+'-'+label
    old=prior(ref,stamp)
    if old:return old
    obj=A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    obj.set_editor_property('used_with_skeletal_mesh',True)
    obj.set_editor_property('two_sided',not lens)
    def node(kind,x,y,**values):
        item=L.create_material_expression(obj,getattr(u,'MaterialExpression'+kind),x,y)
        for k,val in values.items():item.set_editor_property(k,val)
        return item
    def plug(item,prop,socket=''):
        if not L.connect_material_property(item,socket,getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(prop)
    def sample(tex,kind,y):
        return node('TextureSample',-710,y,texture=tex,sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
    if lens:
        obj.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        obj.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        plug(node('Fresnel',-585,580,base_reflect_fraction=.055,exponent=3.3),'OPACITY')
    if isinstance(values,tuple):
        color=node('Constant3Vector',-760,-250,constant=u.LinearColor(*values,1.));outpin=''
    else:
        color=sample(values,'COLOR',-250);outpin='RGB'
    plug(color,'BASE_COLOR',outpin)
    if emissive:
        glow=node('Multiply',-300,480,const_b=emissive)
        if not L.connect_material_expressions(color,outpin,glow,'A'):raise RuntimeError('Sea emission')
        plug(glow,'EMISSIVE_COLOR')
    if dragon:
        nm=sample(image('DragonNormal',out/'WhiteDragon_NormalGL.png',1,True),'NORMAL',175)
        mr=sample(image('DragonMR',out/'WhiteDragon_MR.png',2),'MASKS',535)
        plug(nm,'NORMAL','RGB');plug(mr,'ROUGHNESS','G');plug(mr,'METALLIC','B')
    else:
        plug(node('Constant',-365,-55,r=metal),'METALLIC')
        plug(node('Constant',-365,195,r=roughness),'ROUGHNESS')
    plug(node('Constant',-365,73,r=gloss),'SPECULAR')
    if L.recompile_material(obj):raise RuntimeError('Material '+name)
    return save(obj,stamp)
wool=surface('Hood')
brass=authored('ChasedBrass',(.575,.312,.095),metal=.9,roughness=.285)
sea=authored('Sea',image('Sea',src/'Source/Sea.png'),roughness=.7,gloss=.12,emissive=.46)
boat=authored('FoldedPaper',(.955,.93,.83),roughness=.76,gloss=.16,emissive=.28)
glass=authored('PolishedGlass',(.37,.62,.84),roughness=.081,gloss=.64,lens=True)
publish('Hood',[wool,brass,sea,boat,glass],['Indigo','Brass','Sea','Paper','Glass'])
dragon=authored('WhiteDragon',image('DragonAlbedo',out/'WhiteDragon_BaseColor.png'),dragon=True)
publish('WhiteDragonHead',[dragon],['WhiteDragon'])
