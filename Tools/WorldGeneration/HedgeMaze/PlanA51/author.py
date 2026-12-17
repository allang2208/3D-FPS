"""Maze surfaces, instanced botanical LODs, and unified planar returns."""
from pathlib import Path
import unreal as u
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
exec((recipe.parent/'PlanA20/lib.py').read_text(encoding='utf8'))
folder=out+'/Meshes'
materials=out+'/Materials'
for d in (folder,materials):lib.make_directory(d)
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
products={};entries={};settings={}
def save_part(obj):
    save(obj)
    path=obj.get_path_name().split('.')[0]
    products[obj.get_name()]=path
    print('HM51 SAVED',path,flush=True)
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

def scalar(m,name,default,y):
    return expression(m,u.MaterialExpressionScalarParameter,-1180,y,parameter_name=name,default_value=default)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def cover_texture():
    name='T_HM_A51_Shade'
    directory=out+'/Textures'
    lib.make_directory(directory)
    path=directory+'/'+name
    clean(path)
    if not lib.does_asset_exist(path):
        task=u.AssetImportTask()
        task.filename=str(src/(name+'.tga'))
        task.destination_path=directory
        task.automated=True;task.save=False
        tools.import_asset_tasks([task])
    mask=must(path);mask.modify()
    mask.set_editor_property('srgb',False)
    mask.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
    mask.set_editor_property('address_x',u.TextureAddress.TA_CLAMP)
    mask.set_editor_property('address_y',u.TextureAddress.TA_CLAMP)
    save_part(mask)
    return path
atlas=cover_texture()
def projection(m,idx,uv):
    # Evaluate the two affine transforms once per vertex, not once per pixel.
    y=1420+idx*610
    custom=expression(m,u.MaterialExpressionCustom,-1150,y,code='return float3(SurfaceUV.x*UScale+UBias,SurfaceUV.y*VScale+VBias,Piece);',output_type=typ.CMOT_FLOAT3)
    supplied={'SurfaceUV':uv}
    for j,n in enumerate(('UScale','UBias','VScale','VBias','Piece')):
        supplied[n]=expression(m,u.MaterialExpressionPerInstanceCustomData,-1890,y+106*j,data_index=idx*5+j)
    pins=[]
    for name in supplied:
        p=u.CustomInput();p.set_editor_property('input_name',name);pins.append(p)
    custom.set_editor_property('inputs',pins)
    for name,value in supplied.items():
        if not ed.connect_material_expressions(value,'',custom,name):raise RuntimeError('Mapping '+name)
    v=expression(m,u.MaterialExpressionVertexInterpolator,-800,y)
    if not ed.connect_material_expressions(custom,'',v,''):raise RuntimeError('Invalid bough interpolator')
    return v

def material(leafy):
    name='M_HM_A51_ShadedIvy' if leafy else 'M_HM_A51_IvyReceiver'
    path=materials+'/'+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path);m.modify();ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE if leafy else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('two_sided',True)
    m.set_editor_property('tangent_space_normal',leafy)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('max_world_position_offset_displacement',0. if leafy else 2.)
    wp=world(m)
    eye=expression(m,u.MaterialExpressionCameraPositionWS,-1050,164)
    organ=expression(m,u.MaterialExpressionTextureCoordinate,-1230,853,coordinate_index=1)
    if leafy:
        plant=hm+'/Textures/V10_HangingIvy/T_HM_V10_HangingIvy_'
        pixel=dict(Albedo=texref(m,plant+'BO',-530),VeinAtlas=texref(m,plant+'N',-249),
            Organ=organ,UV=expression(m,u.MaterialExpressionTextureCoordinate,-1240,-620),Wet=wetness(m))
    else:
        ns=expression(m,u.MaterialExpressionVertexNormalWS,-1270,582)
        prefix=hm+'/Textures/T_HMV3_hedge_fig_rich_'
        shared={'World':wp,'UnitNormal':ns,'ScanARH':texref(m,prefix+'ARH',-275)}
        pixel=dict(shared,Eye=eye,ScanBC=texref(m,prefix+'BC',-771),ScanN=texref(m,prefix+'N',-601),
            Wet=wetness(m),DepthCm=scalar(m,'LeafDepthCm',2.45,55),FadeCm=scalar(m,'LeafFadeEndCm',630.,-108))
        uv=expression(m,u.MaterialExpressionTextureCoordinate,-1970,1140)
        pixel.update(CoverMap=texref(m,hm+'/PlanA49/Textures/T_HM_A49_Cover',908),CourtUV=uv,ShadowAtlas=texref(m,atlas,1200))
        for idx in range(3):pixel['Bough'+str(idx)]=projection(m,idx,uv)
    surface=expression(m,u.MaterialExpressionCustom,-420,-283,code=(recipe/('ivy.ush' if leafy else 'relief.ush')).read_text(encoding='utf8'),output_type=typ.CMOT_FLOAT3)
    pins={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,
          'OutSpec':mp.MP_SPECULAR,'OutAO':mp.MP_AMBIENT_OCCLUSION}
    if leafy:pins['OutSSS']=mp.MP_SUBSURFACE_COLOR
    outputs=[]
    for k in list(pins)[1:]:
        p=u.CustomOutput()
        p.set_editor_property('output_name',k)
        p.set_editor_property('output_type',typ.CMOT_FLOAT3 if k in ('OutNormal','OutSSS') else typ.CMOT_FLOAT1)
        outputs.append(p)
    surface.set_editor_property('additional_outputs',outputs)
    # Use explicit distinct sockets, including the normal texture object.
    exact=[]
    for key in pixel:
        entry=u.CustomInput();entry.set_editor_property('input_name',key);exact.append(entry)
    surface.set_editor_property('inputs',exact)
    for key,val in pixel.items():
        if not ed.connect_material_expressions(val,'',surface,key):raise RuntimeError(key)
    for pin,prop in pins.items():
        if not ed.connect_material_property(surface,pin,prop):raise RuntimeError(pin)
    if not leafy:
        offset=expression(m,u.MaterialExpressionCustom,-454,880,code=(recipe/'offset.ush').read_text(encoding='utf8'),output_type=typ.CMOT_FLOAT3)
        connect_inputs(offset,dict(shared,Organ=organ))
        if not ed.connect_material_property(offset,'',mp.MP_WORLD_POSITION_OFFSET):raise RuntimeError('WPO')
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save_part(m)
    return m
wall=material(False)
sprig=material(True)
kit=json.loads((src/'kit.json').read_text())
for key,info in kit.items():
    name=info['name'];path=folder+'/'+name
    clean(path)
    sm=must(path) if lib.does_asset_exist(path) else import_piece(name)
    sm.modify()
    sub.remove_collisions(sm)
    ns=sm.get_editor_property('nanite_settings')
    ns.enabled=False
    sm.set_editor_property('nanite_settings',ns)
    if info['lods']:
        for i,entry in enumerate(info['lods'],1):
            if sub.get_lod_count(sm)<=i and sub.import_lod(sm,i,str(src/'Meshes'/entry['file']))!=i:raise RuntimeError(entry)
        screen=[1.,.515,.247,.128]
        sub.set_lod_screen_sizes(sm,screen)
    for i in range(len(sm.get_editor_property('static_materials'))):sm.set_material(i,sprig)
    if info['lods'] and sub.get_lod_count(sm)!=4:raise RuntimeError('Incomplete tiers '+name)
    save_part(sm)
    entries[key]=path
    bbox=sm.get_bounding_box()
    settings[key]=dict(mesh=path,levels=sub.get_lod_count(sm),lo=[bbox.min.x,bbox.min.y,bbox.min.z],hi=[bbox.max.x,bbox.max.y,bbox.max.z],triangles=[info['triangles']]+[t['triangles'] for t in info['lods']])

receipt('settings',settings)
receipt('meshes',entries)
receipt('materials',{'ivy50_finish':products[sprig.get_name()],'wall51_receiver':products[wall.get_name()]})
receipt('packages',products)
print('HM51 COMPLETE',len(products),flush=True)
