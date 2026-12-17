from pathlib import Path
import unreal as u
import math
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
folder=out+"/Meshes"
materials=out+"/Materials"
for d in [folder,materials]:lib.make_directory(d)
mesh_sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
kit=json.loads((src/"kit.json").read_text())
products={};record={}
def save_part(obj):
    save(obj)
    path=obj.get_path_name().split('.')[0]
    products[obj.get_name()]=path
    print('HM44 SAVED',path,flush=True)
import re
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
def shaderfile(name):
    q=(recipe/(name+'.ush')).read_text(encoding='utf8')
    if 'HM44_TEX' in q:
        # Expand texture macros here so both SM6 paths use the sampler the graph owns.
        body=(recipe/'field.ush').read_text(encoding='utf8').split('#define')[0]
        sam=re.compile(r'HM44_TEX\((\w+),([^)]+)\)')
        hi=sam.sub(r'Texture2DSample(\1,\1Sampler,\2)',q)
        lo=sam.sub(r'Texture2DSampleLevel(\1,\1Sampler,\2,1.)',q)
        q=body+'\n#if PIXELSHADER && !RAYHITGROUPSHADER\n'+hi+'\n#else\n'+lo+'\n#endif\n'
    return q
def world(m):
    wp=expression(m,u.MaterialExpressionWorldPosition,-1810,784)
    wp.set_editor_property('world_position_shader_offset',u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    return wp
def texref(m,path,y):
    im=must(path)
    cs=im.get_editor_property('compression_settings')
    s=u.MaterialSamplerType
    sampler=s.SAMPLERTYPE_COLOR if im.get_editor_property('srgb') else s.SAMPLERTYPE_LINEAR_COLOR
    if cs==u.TextureCompressionSettings.TC_NORMALMAP:sampler=s.SAMPLERTYPE_NORMAL
    if cs==u.TextureCompressionSettings.TC_MASKS:sampler=s.SAMPLERTYPE_MASKS
    return expression(m,u.MaterialExpressionTextureObject,-1040,y,texture=im,sampler_type=sampler)
def uv(m,i):return expression(m,u.MaterialExpressionTextureCoordinate,-1370,-690+148*i,coordinate_index=i)
def shader(name,kind,images):
    path=materials+'/'+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path);m.modify();ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('used_with_nanite',True)
    ins={k:texref(m,p,-351+i*164) for i,(k,p) in enumerate(images.items())}
    ins.update(World=world(m),Wet=wetness(m),UnitNormal=expression(m,u.MaterialExpressionVertexNormalWS,-1310,525))
    if kind=='ivy':ins.update(UV=uv(m,0),Tag=uv(m,1))
    pins={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,'OutSpec':mp.MP_SPECULAR,'OutAO':mp.MP_AMBIENT_OCCLUSION}
    c=expression(m,u.MaterialExpressionCustom,-405,-280,code=shaderfile(kind),output_type=typ.CMOT_FLOAT3)
    outputs=[]
    for key in list(pins)[1:]:
        item=u.CustomOutput()
        item.set_editor_property('output_name',key)
        item.set_editor_property('output_type',typ.CMOT_FLOAT3 if key in ('OutNormal','Glow') else typ.CMOT_FLOAT1)
        outputs.append(item)
    c.set_editor_property('additional_outputs',outputs)
    connect_inputs(c,ins)
    for pin,prop in pins.items():
        if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save_part(m);return m
textures=out+'/Textures'
lib.make_directory(textures)
def texture(suffix,compression):
    name="T_HM_A44_Yew_"+suffix
    path=textures+"/"+name
    clean(path)
    if not lib.does_asset_exist(path):
        task=u.AssetImportTask()
        task.filename=str(src/"Textures"/(name+".png"))
        task.destination_path=textures
        task.destination_name=name
        task.automated=True
        task.save=False
        tools.import_asset_tasks([task])
    texobj=must(path)
    texobj.modify()
    for k,val in [('virtual_texture_streaming',False),('never_stream',False),('max_texture_size',4096),
                  ('compression_settings',compression),('srgb',suffix=='BC'),('lod_bias',0)]:
        texobj.set_editor_property(k,val)
    if suffix=='N':texobj.set_editor_property("flip_green_channel",True)
    save_part(texobj)
    print("HM44 saved",name,flush=True)
    return path
comp=u.TextureCompressionSettings

maps={s:texture(s,c) for s,c in [('BC',comp.TC_BC7),('N',comp.TC_NORMALMAP),('RHM',comp.TC_MASKS)]}
plant=hm+'/Textures/V10_HangingIvy/T_HM_V10_HangingIvy_'
surface=shader('M_HM_A44_ClippedYew','yew',dict(Bush=maps['BC'],BushN=maps['N'],Mask=maps['RHM']))
ivy=shader('M_HM_A44_Leaves','ivy',dict(Ivy=plant+'BO',IvyN=plant+'N'))
for key,info in kit.items():
    name=info['name'];path=folder+'/'+name
    clean(path)
    sm=must(path) if lib.does_asset_exist(path) else import_piece(name)
    sm.modify()
    leafy=key.startswith(('spring_drape','spring_crown'))
    mesh_sub.remove_collisions(sm)
    sm.set_material(0,ivy if leafy else surface)
    ns=sm.get_editor_property('nanite_settings')
    # Keep the joint rings at source precision. The non-colliding leaf
    # clusters can coarsen independently of the wall beneath them.
    ns.enabled=leafy
    ns.explicit_tangents=True
    if hasattr(ns,'preserve_area'):ns.preserve_area=leafy
    ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles=.31 if leafy else 1.
    sm.set_editor_property('nanite_settings',ns)
    save_part(sm)
    record[key]=path
receipt('meshes',record)
receipt('packages',products)
print('HM44 COMPLETE',len(products),flush=True)
