from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
kit=json.loads((src/"kit.json").read_text())
folder=out+"/Meshes"
materials=out+"/Materials"
for d in [materials,folder]:lib.make_directory(d)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def package(obj):return obj.get_path_name().split('.')[0]
def scan(m,folder_name,suffix,y):
    texture=must('/Game/UnrealNormandy/Textures/T_'+folder_name+'_'+suffix)
    cs=texture.get_editor_property('compression_settings')
    s=u.MaterialSamplerType
    sampler=s.SAMPLERTYPE_COLOR if texture.get_editor_property('srgb') else s.SAMPLERTYPE_LINEAR_COLOR
    if cs==u.TextureCompressionSettings.TC_NORMALMAP:sampler=s.SAMPLERTYPE_NORMAL
    if cs==u.TextureCompressionSettings.TC_MASKS:sampler=s.SAMPLERTYPE_MASKS
    if texture.get_editor_property('virtual_texture_streaming'):raise RuntimeError('Virtual texture '+texture.get_name())
    return expression(m,u.MaterialExpressionTextureObject,-1090,y,texture=texture,sampler_type=sampler)
def shader(name,scan_id,filename):
    path=materials+'/'+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path);m.modify();ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('two_sided',filename=='carving')
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_nanite',True)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    ins={'UV':expression(m,u.MaterialExpressionTextureCoordinate,-1090,-630),
         'Tag':expression(m,u.MaterialExpressionTextureCoordinate,-1090,-474,coordinate_index=1),
         'Scan':scan(m,scan_id,'BaseColor',-315),'NMap':scan(m,scan_id,'Normal',-125),
         'PackedMap':scan(m,scan_id,'RHAOM',49),'Wet':wetness(m)}
    if filename=='carving':
        wp=expression(m,u.MaterialExpressionWorldPosition,-1740,625)
        wp.set_editor_property('world_position_shader_offset',u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        tp=u.MaterialPositionTransformSource
        lp=expression(m,u.MaterialExpressionTransformPosition,-1350,625,transform_source_type=tp.TRANSFORMPOSSOURCE_WORLD,transform_type=tp.TRANSFORMPOSSOURCE_INSTANCE)
        if not ed.connect_material_expressions(wp,'',lp,''):raise RuntimeError("Local space")
        ins['LocalCm']=lp
    else:
        ins['Clock']=expression(m,u.MaterialExpressionTime,-1030,607)
        ins['Rand']=expression(m,u.MaterialExpressionPerInstanceRandom,-1030,768)
    typ=u.CustomMaterialOutputType
    code='\n'.join((recipe/(p+'.ush')).read_text(encoding='utf8') for p in ['surface',filename])
    c=expression(m,u.MaterialExpressionCustom,-438,-295,code=code,output_type=typ.CMOT_FLOAT3)
    mp=u.MaterialProperty
    pins={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,
          'OutSpec':mp.MP_SPECULAR,'OutMetal':mp.MP_METALLIC,'OutEm':mp.MP_EMISSIVE_COLOR,'OutAO':mp.MP_AMBIENT_OCCLUSION}
    outputs=[]
    for key in list(pins)[1:]:
        item=u.CustomOutput()
        item.set_editor_property('output_name',key)
        item.set_editor_property('output_type',typ.CMOT_FLOAT3 if key in ('OutNormal','OutEm') else typ.CMOT_FLOAT1)
        outputs.append(item)
    c.set_editor_property('additional_outputs',outputs)
    connect_inputs(c,ins)
    for pin,prop in pins.items():
        if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save(m)
    print('HM35 saved',package(m),flush=True)
    return m
mats={'HM35_Vault':must(hm+"/PlanA32/Materials/M_HM_A32_Pavilion"),
      'HM35_Wax':must(hm+"/PlanA32/Materials/M_HM_A32_CourtVotives"),
      'HM35_Stone':shader('M_HM_A35_CutLimestone','StoneSurface_00A','carving'),
      'HM35_Forge':shader('M_HM_A35_HammeredMetal','MetalRust_00A','ironwork')}
saved={};details={}
for key,stem in [('ossuary_pavilion','MoonPavilion'),('ossuary_court_brazier','CryptBrazier'),('ossuary_court_candelabra','CourtCandelabrum')]:
    name='SM_HM_A35_'+stem
    clean(folder+"/"+name)
    sm=import_piece(name)
    sm.modify()
    ns=sm.get_editor_property('nanite_settings')
    if stem=='MoonPavilion':
        ns.enabled=True;ns.explicit_tangents=True
        ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles=1.
        ns.keep_percent_triangles=1.
        ns.trim_relative_error=0.
        sm.set_editor_property('nanite_settings',ns)
        sm.get_editor_property('body_setup').set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    else:
        ns.enabled=False
        sm.set_editor_property('nanite_settings',ns)
        sub.remove_collisions(sm)
        if stem=='CryptBrazier':sub.add_simple_collisions(sm,u.ScriptCollisionShapeType.BOX)
        for lod in (1,2):
            filename=src/'Meshes'/(name+'_LOD%d.fbx'%lod)
            if sub.import_lod(sm,lod,str(filename))!=lod:raise RuntimeError(str(filename))
        # LOD0 through normal first-person viewing distances. No silhouette card.
        sub.set_lod_screen_sizes(sm,[1.,.127,.054] if stem=='CryptBrazier' else [1.,.159,.069])
        if stem=='CourtCandelabrum':
            sm.set_editor_property("positive_bounds_extension",u.Vector(2,2,1))
            sm.set_editor_property("negative_bounds_extension",u.Vector(2,2,1))
    names=kit[name]['slots']
    bindings=[]
    for i,slot in enumerate(sm.get_editor_property('static_materials')):
        desc=str(slot.material_slot_name)
        match=[k for k in names if k.lower() in desc.lower()]
        if not match and len(names)==len(sm.get_editor_property('static_materials')):match=[names[i]]
        if not match:raise RuntimeError(name+' unknown slot '+desc)
        material=mats[match[0]]
        sm.set_material(i,material)
        bindings.append([i,desc,package(material)])
    save(sm)
    saved[key]=package(sm)
    details[key]=bindings
    print('HM35 saved',stem,bindings,flush=True)
receipt('meshes',saved)
receipt('slots',details)
