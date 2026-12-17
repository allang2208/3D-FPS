from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
folder=out+"/Meshes"
materials=out+"/Materials"
textures=out+"/Textures"
for d in [materials,textures,folder]:lib.make_directory(d)
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def clone(source,target):
    clean(target)
    obj=must(target) if lib.does_asset_exist(target) else lib.duplicate_asset(source,target)
    if not obj:raise RuntimeError("Cannot duplicate "+source)
    obj.modify()
    return obj
def package(obj):
    return obj.get_path_name().split('.')[0]

def texture(suffix,compression):
    name="T_HM_A32_Pavilion_"+suffix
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
                  ('compression_settings',compression),('srgb',suffix=='D'),('lod_bias',0)]:
        texobj.set_editor_property(k,val)
    if suffix=='N':texobj.set_editor_property("flip_green_channel",True)
    save(texobj)
    print("HM32 saved",name,flush=True)
    return path
comp=u.TextureCompressionSettings
maps={s:texture(s,c) for s,c in [('D',comp.TC_BC7),('N',comp.TC_NORMALMAP),('MR',comp.TC_MASKS)]}

def shader(name,source,is_stone):
    path=materials+"/"+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path)
        m.modify()
        ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
    m.set_editor_property("blend_mode",u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model",u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("used_with_instanced_static_meshes",True)
    m.set_editor_property("two_sided",is_stone)
    if is_stone:m.set_editor_property("used_with_nanite",True)
    ins={"UV":expression(m,u.MaterialExpressionTextureCoordinate,-1090,-655),
         "Tag":expression(m,u.MaterialExpressionTextureCoordinate,-1090,-510,coordinate_index=1),
         "Wet":wetness(m),
         "Pore":tex(m,hm+"/Textures/T_HM_stone_gate_pillar_N","N",-355)}
    if is_stone:
        for j,(key,s,kind) in enumerate([("ColorMap","D","B"),("StoneN","N","N"),("MR","MR","R")]):
            ins[key]=tex(m,maps[s],kind,-187+j*153)
    else:
        ins.update(Rand=expression(m,u.MaterialExpressionPerInstanceRandom,-1000,-175),
                   Clock=expression(m,u.MaterialExpressionTime,-1000,-37),
                   Eye=expression(m,u.MaterialExpressionCameraVectorWS,-1000,115))
    typ=u.CustomMaterialOutputType
    c=expression(m,u.MaterialExpressionCustom,-463,-285,code=(recipe/source).read_text(encoding="utf8"),output_type=typ.CMOT_FLOAT3)
    mp=u.MaterialProperty
    pins={"return":mp.MP_BASE_COLOR,"OutNormal":mp.MP_NORMAL,"OutRough":mp.MP_ROUGHNESS,"OutSpec":mp.MP_SPECULAR,
          "OutAO":mp.MP_AMBIENT_OCCLUSION,"OutMetal":mp.MP_METALLIC,"OutEm":mp.MP_EMISSIVE_COLOR}
    outputs=[]
    for k in list(pins)[1:]:
        item=u.CustomOutput()
        item.set_editor_property("output_name",k)
        item.set_editor_property("output_type",typ.CMOT_FLOAT3 if k in ("OutNormal","OutEm") else typ.CMOT_FLOAT1)
        outputs.append(item)
    c.set_editor_property("additional_outputs",outputs)
    connect_inputs(c,ins)
    for pin,prop in pins.items():
        if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
    if not is_stone:
        wind=expression(m,u.MaterialExpressionCustom,-386,438,code="""
float p=21.73*frac(Tag.x)+6.283185*Rand;
float h=step(7.,Tag.x)*pow(saturate(Tag.y),1.65);
float twist=.43*sin(5.77*T+p)+.13*sin(11.24*T+2.*p);
return h*float3(twist+.11*sin(T*3.1),.23*cos(T*6.8+p),.32*sin(T*9.6+p));
""",output_type=typ.CMOT_FLOAT3)
        connect_inputs(wind,{"Tag":ins["Tag"],"T":ins["Clock"],"Rand":ins["Rand"]})
        if not ed.connect_material_property(wind,"",mp.MP_WORLD_POSITION_OFFSET):raise RuntimeError("Flame")
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save(m)
    print("HM32 saved",path,flush=True)
    return m

stone=shader("M_HM_A32_Pavilion","pavilion.ush",True)
wax=shader("M_HM_A32_CourtVotives","votives.ush",False)
saved={}
for k,name in [('original','PavilionOriginal'),('ossuary_pavilion','MoonCourtPavilion'),('ossuary_court_votives','CourtVotives')]:
    ident='SM_HM_A32_'+name
    clean(folder+"/"+ident)
    sm=import_piece(ident)
    sm.modify()
    ns=sm.get_editor_property("nanite_settings")
    if k!="ossuary_court_votives":
        ns.enabled=True
        ns.explicit_tangents=True
        ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles=1.
        ns.keep_percent_triangles=1.
        ns.trim_relative_error=0.
        sm.set_editor_property("nanite_settings",ns)
        # Match all four openings, octagonal steps and the raised luminaire.
        bs=sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag",u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        mat=stone
    else:
        ns.enabled=False
        sm.set_editor_property("nanite_settings",ns)
        sub.remove_collisions(sm)
        for idx in (1,2):
            f=str(src/"Meshes"/(ident+"_LOD%d.fbx"%idx))
            if sub.import_lod(sm,idx,f)!=idx:raise RuntimeError(f)
        sub.set_lod_screen_sizes(sm,[1.,.072,.026])
        sm.set_editor_property("positive_bounds_extension",u.Vector(1,1,1))
        sm.set_editor_property("negative_bounds_extension",u.Vector(1,1,1))
        mat=wax
    for j in range(len(sm.get_editor_property("static_materials"))):sm.set_material(j,mat)
    save(sm)
    saved[k]=package(sm)
    print("HM32 saved",package(sm),flush=True)
receipt('meshes',saved)
