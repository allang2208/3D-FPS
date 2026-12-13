from pathlib import Path
import json, os, shutil
import unreal as u

src=Path(globals().get('TOWN_SOURCE') or os.environ['TOWN_SOURCE'])
batch=Path(globals().get('TOWN_BATCH') or os.environ['TOWN_BATCH'])
batch.mkdir(parents=True,exist_ok=True)
mesh_only=globals().get('TOWN_MESH_ONLY',False) or os.getenv('TOWN_MESH_ONLY')=='1'
parts=json.loads((src/'parts.json').read_text(encoding='utf8'))
fit=json.loads((src/'placement.json').read_text(encoding='utf8'))
expected={'SM_TE_'+r for r in ('Stone','Harness','Crystal','Veins','Dust')}
refined=fit.get('version')=='AmberR4'
amber=refined or fit.get('version')=='AmberR3'
if amber:expected.add('SM_TE_Link')
if set(parts)!=expected or fit['unit']!='cm':raise RuntimeError('Use a complete centimetre export')
dest='/Game/WorldGeneration/HillsNightRaid/TownEnergy'+('/'+fit['version'] if amber else '')
tag='TownEnergy'+fit['version'] if amber else 'TownEnergyR1'
assets=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
ed=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
lib=u.MaterialEditingLibrary
assets.make_directory(dest)
receipt={'saved':[],'meshes':{},'placement':fit,'source':str(src)}
def save(obj):
    if not obj:raise RuntimeError('Missing TownEnergy asset')
    assets.set_metadata_tag(obj,'AuthoringSource',tag)
    if not assets.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+obj.get_name())
    receipt['saved'].append(obj.get_path_name())
    u.log('TE_SAVED '+obj.get_path_name())
def owned(name):
    path=dest+'/'+name
    if not assets.does_asset_exist(path):return None
    asset=assets.load_asset(path)
    if str(assets.get_metadata_tag(asset,'AuthoringSource'))!=tag:
        raise RuntimeError('Unowned asset '+path)
    return asset
P=u.MaterialProperty
if refined and not mesh_only:
    import runpy
    finish=runpy.run_path(str(Path(__file__).with_name('amber_refined.py')))['shade']
    channels=json.loads((src/'Surface/channels.json').read_text(encoding='utf8'))
    receipt['textures']=channels
    for name in channels:
        owned(name)
        task=u.AssetImportTask()
        task.filename=str(src/'Surface'/(name+'.png'))
        task.destination_path=dest
        task.destination_name=name
        task.automated=True
        task.replace_existing=True
        task.save=False
        tools.import_asset_tasks([task])
        tex=assets.load_asset(dest+'/'+name)
        if not isinstance(tex,u.Texture2D):raise RuntimeError('Texture import failed: '+name)
        tex.set_editor_property('srgb',False)
        tex.set_editor_property('never_stream',False)
        tex.set_editor_property('virtual_texture_streaming',False)
        tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property('max_texture_size',2048)
        save(tex)
def make(key,color,metal,rough):
    name='M_TE_'+key
    mat=owned(name) or tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    def expr(typ,x,y,**params):
        n=lib.create_material_expression(mat,typ,x,y)
        for k,v in params.items():n.set_editor_property(k,v)
        return n
    def connect(n,prop):
        if not lib.connect_material_property(n,'',prop):raise RuntimeError(str(prop))
    def scalar(prop,value,y):
        connect(expr(u.MaterialExpressionConstant,-320,y,r=float(value)),prop)
    def formula(code,values,y,float1=False):
        n=expr(u.MaterialExpressionCustom,-590,y,code=code,desc='TownEnergy_'+key,
            output_type=u.CustomMaterialOutputType.CMOT_FLOAT1 if float1 else u.CustomMaterialOutputType.CMOT_FLOAT3)
        args=[]
        for name in values:
            a=u.CustomInput()
            a.set_editor_property('input_name',name)
            args.append(a)
        n.set_editor_property('inputs',args)
        for name,node in values.items():
            if not lib.connect_material_expressions(node,'',n,name):raise RuntimeError(name)
        return n
    if refined:
        finish(key,mat,expr,formula,scalar,connect,dest)
        lib.recompile_material(mat)
        save(mat)
        return mat
    if amber and key=='Iron':
        mat.set_editor_property('used_with_instanced_static_meshes',True)
    if amber and key in ('Crystal','Dark','Rock','Receiver','Veins','Dust'):
        import runpy
        recipe=Path(__file__).with_name('amber_materials.py')
        runpy.run_path(str(recipe))['shade'](key,mat,expr,formula,scalar,connect)
        lib.recompile_material(mat)
        save(mat)
        return mat
    if key=='Crystal':
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    if key in ('Dust','Veins'):
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    else:
        scalar(P.MP_METALLIC,metal,-236)
        scalar(P.MP_ROUGHNESS,rough,-135)
        pigment=expr(u.MaterialExpressionConstant3Vector,-1000,-580,constant=u.LinearColor(*color,1.))
        uv=expr(u.MaterialExpressionTextureCoordinate,-1070,-270)
        if key not in ('Crystal','Dark'):
            pigment=formula("""float2 p=U*13.7;
float2 cell=floor(p*6.0); float n=frac(52.982*frac(dot(cell,float2(.06711,.005837))));
float wear=sin(p.x+sin(p.y*2.65))*sin(p.y*.73+sin(p.x*1.72));
return C*(.76+.34*n+.21*wear);""",dict(U=uv,C=pigment),-540)
        connect(pigment,P.MP_BASE_COLOR)
    if key in ('Crystal','Veins','Dust'):
        t=expr(u.MaterialExpressionTime,-1160,160)
        if key=='Crystal':
            f=expr(u.MaterialExpressionFresnel,-1160,550,exponent=3.1)
            connect(formula('return .34+.58*Rim;',dict(Rim=f),400,True),P.MP_OPACITY)
            glow=formula('return float3(1.,.45,.055)*(.31+.08*sin(T*1.53)+1.28*Rim);',dict(Rim=f,T=t),80)
        elif key=='Veins':
            glow=formula('return float3(1.,.55,.082)*(3.25+.8*sin(T*1.53));',dict(T=t),50)
        else:
            uv=expr(u.MaterialExpressionTextureCoordinate,-1040,470)
            glow=formula('return float3(1.,.58,.105)*(4.0+2.65*sin(T*2.3+U.x*12.));',dict(T=t,U=uv),40)
            # Vertex phase and rate are constant over the vertices of a given mote.
            connect(formula("""float phase=U.x*6.2831853;
float a=phase+T*(.73+U.y*.39);
return float3(7.*sin(a),6.*cos(a),49.*sin(.78*a));""",dict(T=t,U=uv),380),P.MP_WORLD_POSITION_OFFSET)
        connect(glow,P.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    save(mat)
    return mat
if mesh_only:
    dirty={p.get_path_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    if any(dest+'/'+name in dirty for name in expected):raise RuntimeError('Unsaved TownEnergy mesh edits')
    for name in sorted(expected):
        if not owned(name):raise RuntimeError('Missing original '+name)
mats={k:(owned('M_TE_'+k) if mesh_only else make(k,c,m,r)) for k,c,m,r in [
 ('Rock',(.146,.142,.135),.02,.68),('Receiver',(.128,.119,.102),.06,.46),
 ('Bronze',(.355,.196,.064),.77,.39),('Iron',(.077,.068,.058),.85,.4),
 ('Crystal',(.94,.483,.049),.03,.069),('Dark',(.031,.028,.023),.22,.65),
 ('Veins',(0,0,0),0.,0.),('Dust',(0,0,0),0.,0.)]}
if amber:mats['Moss']=owned('M_TE_Moss') if mesh_only else make('Moss',(.055,.073,.018),.01,.89)
lod={'Stone':[(1.,1.),(.37,.41),(.095,.16),(.035,.066)],
     'Harness':[(1.,1.),(.39,.48),(.13,.19),(.043,.086)],
     'Veins':[(1.,1.),(.35,.47),(.095,.24)]}
boxes={'Stone':[(0.,0.,12.,388.,125.,24.),(0.,0.,12.,125.,388.,24.),(0.,0.,12.,282.,282.,24.),
                (0.,0.,12.,346.,202.,24.),(0.,0.,12.,202.,346.,24.)],
       'Harness':[],'Dust':[],'Veins':[],'Crystal':[(0.,0.,219.,90.,84.,172.),(0.,0.,219.,49.,47.,242.)]}
if not all(mats.values()):raise RuntimeError('Missing TownEnergy materials')
xy,sz,q,z0=(fit[k] for k in ('plate_xy','plate_z','quartz','shift_cm'))
boxes['Stone']=[(x*xy,y*xy,z*sz,sx*xy,sy*xy,h*sz) for x,y,z,sx,sy,h in boxes['Stone']]
boxes['Crystal']=[(x*q,y*q,z*q+z0,sx*q,sy*q,h*q) for x,y,z,sx,sy,h in boxes['Crystal']]
if amber:
    lod['Link']=[(1.,1.),(.52,.06),(.21,.023)]
    if refined:
        lod['Stone']=[(1.,1.),(.43,.56),(.16,.275),(.052,.127),(.022,.061)]
        lod['Harness']=[(1.,1.),(.52,.46),(.21,.195),(.084,.081)]
        lod['Veins']=[(1.,1.),(.5,.49),(.215,.235),(.081,.128)]
        # Link is drawn via a 4-chain ISM (~580 cm combined bounds); tune screen sizes to ISM bounds.
        lod['Link']=[(1.,1.),(.49,.26),(.23,.11)]
    boxes['Link']=[]
    # Upper and lower taper also participate in the interaction trace.
    for side in (-1,1):
        for dz,width,height in [(128.,24.,17.),(142.,10.,11.)]:
            boxes['Crystal'].append((0.,0.,(219.+side*dz)*q+z0,width*q,width*q,height*q))
    for role in ('Crystal','Stone'):
        sc=fit['group_scale']
        boxes[role]=[(x*sc,y*sc,z*sc+fit['z_anchor'],a*sc,b*sc,c*sc) for x,y,z,a,b,c in boxes[role]]
for name,info in parts.items():
    role=name.split('_')[-1]
    if mesh_only and os.getenv('TOWN_PART') and role!=os.environ['TOWN_PART']:continue
    owned(name)
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal=False
    opts.import_mesh=True
    opts.import_materials=False
    opts.import_textures=False
    data=opts.static_mesh_import_data
    data.combine_meshes=True
    data.convert_scene=False
    data.convert_scene_unit=False
    data.import_uniform_scale=1.
    data.auto_generate_collision=False
    data.generate_lightmap_u_vs=False
    data.normal_import_method=(u.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS if amber and role=='Stone'
        else u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    task=u.AssetImportTask()
    task.filename=str(src/(name+'.fbx'))
    target='SM_TE_Plinth' if refined and role=='Stone' else name
    if target!=name:owned(target)
    task.destination_name=target
    task.destination_path=dest
    task.options=opts
    task.factory=u.FbxFactory()
    task.automated=True
    task.replace_existing=True
    task.replace_existing_settings=True
    task.save=False
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:raise RuntimeError('Import failed '+name)
    mesh=assets.load_asset(dest+'/'+target)
    if not mesh:raise RuntimeError('Missing imported mesh '+name)
    for i,slot in enumerate(mesh.static_materials):
        key=str(slot.material_slot_name).removeprefix('TE_')
        mesh.set_material(i,mats[key])
    nanite_fallbacks={'Stone':0.50,'Harness':0.60,'Veins':0.58}
    settings=mesh.get_editor_property('nanite_settings').copy()
    if refined and role in nanite_fallbacks:
        settings.set_editor_property('enabled',True)
        settings.set_editor_property('explicit_tangents',True)
        settings.set_editor_property('generate_fallback',u.NaniteGenerateFallback.ENABLED)
        settings.set_editor_property('fallback_target',u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        settings.set_editor_property('fallback_percent_triangles',nanite_fallbacks[role])
    else:
        settings.set_editor_property('enabled',False)
    mesh.set_editor_property('nanite_settings',settings)
    levels=u.StaticMeshReductionOptions()
    rules=[]
    for fraction,size in lod.get(role,[(1.,1.)]):
        entry=u.StaticMeshReductionSettings()
        entry.percent_triangles=fraction
        entry.screen_size=size
        rules.append(entry)
    levels.reduction_settings=rules
    levels.auto_compute_lod_screen_size=False
    if role in lod and ed.set_lods(mesh,levels)<1:raise RuntimeError('LOD build failed '+name)
    if refined and role in nanite_fallbacks and hasattr(u,'PlazaInstanceTools'):
        if not u.PlazaInstanceTools.build_nanite_data(mesh):raise RuntimeError('Nanite build failed '+target)
    if role=='Dust':
        mesh.set_editor_property('positive_bounds_extension',u.Vector(20,20,86))
        mesh.set_editor_property('negative_bounds_extension',u.Vector(20,20,86))
    if refined:
        if role=='Stone':
            # The close bevels around the 96 hairline ticks share the same mesh
            # as the large blocks. Retain the authoring tangents and full UVs.
            settings0=ed.get_lod_build_settings(mesh,0)
            settings0.set_editor_property('use_full_precision_u_vs',True)
            settings0.set_editor_property('use_high_precision_tangent_basis',True)
            settings0.set_editor_property('recompute_tangents',True)
            settings0.set_editor_property('recompute_normals',True)
            ed.set_lod_build_settings(mesh,0,settings0)
        receipt.setdefault('bindings',{})[target]=[str(s.material_slot_name) for s in mesh.static_materials]
    if not boxes[role]:
        save(mesh)
        receipt['meshes'][name]=info
        continue
    body=mesh.get_editor_property('body_setup')
    agg=body.get_editor_property('agg_geom')
    elements=[]
    for x,y,z,sx,sy,sz in boxes[role]:
        elem=u.KBoxElem()
        elem.set_editor_property('center',u.Vector(x,y,z))
        for axis,value in zip('xyz',(sx,sy,sz)):elem.set_editor_property(axis,value)
        elements.append(elem)
    agg.set_editor_property('box_elems',elements)
    body.set_editor_property('agg_geom',agg)
    body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    mesh.set_editor_property('body_setup',body)
    shapes=u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
    u.GeometryScript_Collision.set_simple_collision_of_static_mesh(shapes,mesh,u.GeometryScriptSetSimpleCollisionOptions())
    save(mesh)
    receipt['meshes'][target]=dict(info,boxes=boxes[role])
if refined and hasattr(u,'AssetCompilingManager'):
    u.AssetCompilingManager.get().finish_all_compilation()
(batch/'imported.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
u.log('TE_IMPORT_DONE')
