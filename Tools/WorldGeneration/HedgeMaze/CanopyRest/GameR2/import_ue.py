"""UE5.8 private authoring only. Never resave the weather field, foliage donors, or V32 paving."""
from pathlib import Path
import os,json,unreal as u
stage=Path(os.environ['T8_HOST'])
source=Path(os.environ['T8_GAME'])
recipe=Path(os.environ['T8_RECIPE'])
dest='/Game/Dungeons/HedgeMaze/CanopyRestR2'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('private host required')
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
mp=u.MaterialProperty
mode=u.MaterialSamplerType
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
if not lib.does_directory_exist(dest):lib.make_directory(dest)
def must(path):
    obj=lib.load_asset(path)
    if not obj:raise RuntimeError(path)
    return obj
def save(a):
    if not a.get_path_name().startswith(dest+'/') or not lib.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
    print('T8 SAVED',a.get_name(),flush=True)
def load(file):
    t=u.AssetImportTask()
    t.filename=str(file);t.destination_path=dest;t.automated=True;t.replace_existing=True;t.save=False
    if file.suffix=='.fbx':
        o=u.FbxImportUI();o.automated_import_should_detect_type=False;o.import_as_skeletal=False
        o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        o.import_materials=False;o.import_textures=False
        d=o.static_mesh_import_data
        d.import_uniform_scale=1.;d.convert_scene_unit=False;d.combine_meshes=False
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        d.normal_generation_method=u.FBXNormalGenerationMethod.BUILT_IN
        d.auto_generate_collision=False;d.one_convex_hull_per_ucx=True;d.generate_lightmap_u_vs=False
        t.options=o
    tools.import_asset_tasks([t])
    return must(dest+'/'+file.stem)
images={}
for suffix in ['Rest_BC','Rest_N','Rest_MR','Oak_BC','Oak_N']:
    name='T_CR2_'+suffix
    p=dest+'/'+name
    if lib.does_asset_exist(p):images[suffix]=must(p);continue
    t=load(source/(name+'.png'));fmt=u.TextureCompressionSettings
    t.set_editor_property('srgb',suffix.endswith('_BC'))
    t.set_editor_property('compression_settings',fmt.TC_NORMALMAP if suffix.endswith('_N') else (fmt.TC_MASKS if suffix.endswith('_MR') else fmt.TC_DEFAULT))
    t.set_editor_property('never_stream',False)
    if suffix=='Oak_BC':
        t.set_editor_property('do_scale_mips_for_alpha_coverage',True)
        t.set_editor_property('alpha_coverage_thresholds',u.Vector4(0.,0.,0.,.44))
    save(t);images[suffix]=t
def node(cls,x,y,**kw):
    e=ed.create_material_expression(m,cls,x,y)
    for k,v in kw.items():e.set_editor_property(k,v)
    return e
def prop(n,p,output=''):
    if not ed.connect_material_property(n,output,getattr(mp,'MP_'+p)):raise RuntimeError(p)
def tex(suffix,y):
    kind=mode.SAMPLERTYPE_COLOR if suffix.endswith('_BC') else (mode.SAMPLERTYPE_NORMAL if suffix.endswith('_N') else mode.SAMPLERTYPE_MASKS)
    return node(u.MaterialExpressionTextureSample,-1300,y,texture=images[suffix],sampler_type=kind)
def uv(i,y):
    return node(u.MaterialExpressionTextureCoordinate,-1240,y,coordinate_index=i)
def custom(code,ins,y,sz=3,extras=()):
    expr=node(u.MaterialExpressionCustom,-458,y,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3 if sz==3 else u.CustomMaterialOutputType.CMOT_FLOAT1)
    arr=[]
    for k in ins:
        param=u.CustomInput();param.set_editor_property('input_name',k);arr.append(param)
    expr.set_editor_property('inputs',arr)
    if extras:
        out=[]
        for k in extras:
            v=u.CustomOutput();v.set_editor_property('output_name',k);v.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1);out.append(v)
        expr.set_editor_property('additional_outputs',out)
    for k,(a,pin) in ins.items():
        if not ed.connect_material_expressions(a,pin,expr,k):raise RuntimeError(k)
    expr.set_editor_property('code',code)
    return expr
def scalar(p,v,y):prop(node(u.MaterialExpressionConstant,-326,y,r=v),p)
palette={}
for kind in ['Rest','Twigs','Leaves']:
    name='M_CR2_'+kind
    m=must(dest+'/'+name) if lib.does_asset_exist(dest+'/'+name) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    if kind=='Rest':
        m.set_editor_property('used_with_nanite',True)
        wet=node(u.MaterialExpressionCollectionParameter,-1250,1030,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness')
        args={'Base':(tex('Rest_BC',-630),'RGB'),'Pack':(tex('Rest_MR',-270),'RGB'),'Pos':(uv(1,430),''),'Ht':(uv(2,650),''),'Rain':(wet,'')}
        n=custom((recipe/'heirloom.ush').read_text(encoding='utf8'),args,-352,extras=['Rough','Metal','Spec','AO'])
        for pin,propname in [('return','BASE_COLOR'),('Rough','ROUGHNESS'),('Metal','METALLIC'),('Spec','SPECULAR'),('AO','AMBIENT_OCCLUSION')]:prop(n,propname,pin)
        prop(tex('Rest_N',83),'NORMAL','RGB')
    elif kind=='Twigs':
        m.set_editor_property('two_sided',True)
        prop(node(u.MaterialExpressionConstant3Vector,-420,-152,constant=u.LinearColor(.057,.041,.022,1.)),'BASE_COLOR')
        scalar('SPECULAR',.16,198);scalar('ROUGHNESS',.78,330)
    else:
        m.set_editor_property('two_sided',True)
        m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        m.set_editor_property('opacity_mask_clip_value',.44)
        m.set_editor_property('max_world_position_offset_displacement',4.)
        leaf=tex('Oak_BC',-585)
        tone=uv(2,-245);phase=uv(3,-65)
        rain=node(u.MaterialExpressionCollectionParameter,-1300,90,collection=must('/Game/Weather/Materials/MPC_FPS_Weather'),parameter_name='WeatherWetness')
        pigment=custom('float3 oak=Blade.rgb*float3(Tint.xy,Phase.x)*float3(2.18,1.90,2.12); float luma=dot(oak,float3(.2126,.7152,.0722)); return saturate((lerp(oak,luma.xxx,.13)*.95+float3(.0022,.0032,.0019))*(1.-.15*Wet));',
              {'Blade':(leaf,'RGB'),'Tint':(tone,''),'Phase':(phase,''),'Wet':(rain,'')},-500)
        prop(pigment,'BASE_COLOR');prop(leaf,'OPACITY_MASK','A')
        prop(custom('return Albedo.rgb*float3(.55,.79,.48);',{'Albedo':(pigment,'')},-250),'SUBSURFACE_COLOR')
        prop(custom('return normalize(float3(Veins.xy*.52,max(.65,Veins.z)));',{'Veins':(tex('Oak_N',307),'RGB')},0),'NORMAL')
        prop(custom('return .675-.10*Tint.y-.102*Wet;',{'Tint':(tone,''),'Wet':(rain,'')},210,1),'ROUGHNESS')
        scalar('SPECULAR',.17,364)
        air=node(u.MaterialExpressionCollectionParameter,-1280,790,collection=must('/Game/Fluids/GardenWeather/MPC_GW_Local'),parameter_name='GWAir')
        inputs={'Air':(air,''),'Warp':(uv(1,986),''),'Phase':(phase,''),'Clock':(node(u.MaterialExpressionTime,-1280,1170),''),'Eye':(node(u.MaterialExpressionCameraPositionWS,-1280,1360),''),'Wpos':(node(u.MaterialExpressionWorldPosition,-1280,1510),'')}
        prop(custom((recipe/'wind.ush').read_text(encoding='utf8'),inputs,650),'WORLD_POSITION_OFFSET')
    ed.recompile_material(m);save(m);palette[kind]=m
def describe(sm):
    n=sm.get_editor_property('nanite_settings')
    box=sm.get_bounding_box()
    return dict(nanite=n.enabled,tangents=n.explicit_tangents,convex=sub.get_convex_collision_count(sm),
     tris=[sm.get_num_triangles(i) for i in range(sub.get_lod_count(sm))],sizes=list(sub.get_lod_screen_sizes(sm)),
     min=str(box.min),max=str(box.max),slots=[x.get_editor_property('material_interface').get_name() if x.get_editor_property('material_interface') else None for x in sm.get_editor_property('static_materials')])
records={}
for key in ('Rest','Coping','Oak'):
    name='SM_CR2_'+key;p=dest+'/'+name
    sm=must(p) if lib.does_asset_exist(p) and key!='Rest' else load(source/(name+'.fbx'))
    sm.modify()
    if key=='Oak':
        for i in range(1,4):
            if sub.get_lod_count(sm)<=i:
                if sub.import_lod(sm,i,str(source/(name+'_LOD%d.fbx'%i)))!=i:raise RuntimeError('leaf LOD '+str(i))
        if not sub.set_lod_screen_sizes(sm,[1.,.235,.113,.054]):raise RuntimeError('screen sizes')
        for i,slot in enumerate(sm.get_editor_property('static_materials')):
            label=str(slot.get_editor_property('imported_material_slot_name'))
            print('T8 slot',i,label,flush=True)
            if 'Leaves' in label: mat=palette['Leaves']
            elif 'Twigs' in label: mat=palette['Twigs']
            else:raise RuntimeError('unexpected oak slot '+label)
            sm.set_material(i,mat)
        sm.set_editor_property('positive_bounds_extension',u.Vector(4,4,4))
        sm.set_editor_property('negative_bounds_extension',u.Vector(4,4,4))
    elif key=='Coping':sm.set_material(0,must('/Game/Dungeons/HedgeMaze/BrokenWingCourtR2/M_BW2_Cap'))
    else:
        sm.set_material(0,palette['Rest'])
        n=sm.get_editor_property('nanite_settings');n.enabled=True;n.explicit_tangents=True
        n.generate_fallback=u.NaniteGenerateFallback.ENABLED;n.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        n.fallback_percent_triangles=.4;sm.set_editor_property('nanite_settings',n)
    save(sm)
    records[name]=describe(sm)
    print('T8 mesh',name,records[name],flush=True)
(stage/'T8_saved.json').write_text(json.dumps(records,indent=2))
